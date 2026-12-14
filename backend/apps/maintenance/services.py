import hashlib
import hmac
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import log_event
from apps.employees.models import Employee
from apps.inventory.models import InventoryItem, StockMovement, Store
from apps.inventory.services import record_stock_movement
from apps.notifications.models import NotificationTemplate
from apps.notifications.services import create_notification

from .gl_integration import post_work_order_to_gl
from .models import (
    MaintenanceRequest,
    WorkOrder,
    WorkOrderDispatch,
    WorkOrderDispatchEvent,
    WorkOrderPartIssue,
    WorkOrderUpdate,
)
from .provider_dispatch import deliver_work_order_dispatch

DERIVED_STATUSES = {
    WorkOrder.Status.DRAFT: MaintenanceRequest.Status.APPROVED,
    WorkOrder.Status.ASSIGNED: MaintenanceRequest.Status.APPROVED,
    WorkOrder.Status.IN_PROGRESS: MaintenanceRequest.Status.IN_PROGRESS,
    WorkOrder.Status.COMPLETED: MaintenanceRequest.Status.COMPLETED,
    WorkOrder.Status.CANCELLED: MaintenanceRequest.Status.CANCELLED,
}

MAINTENANCE_PROVIDER_CALLBACK_STATUSES = {
    "accepted": WorkOrderDispatch.Status.ACKNOWLEDGED,
    "acknowledged": WorkOrderDispatch.Status.ACKNOWLEDGED,
    "failed": WorkOrderDispatch.Status.FAILED,
    "rejected": WorkOrderDispatch.Status.FAILED,
}


def _resolve_employee(value):
    if value is None or isinstance(value, Employee):
        return value
    employee = Employee.objects.filter(pk=value).first()
    if employee is None:
        raise ValidationError({"assigned_to": "Unknown employee."})
    return employee


def _validate_same_institution(related, institution_id, label):
    if related.institution_id != institution_id:
        raise ValidationError(
            {label: f"The selected {label.replace('_', ' ')} is outside the institution scope."}
        )


def _validate_compatible_campus(first_campus_id, second_campus_id, label):
    if first_campus_id and second_campus_id and first_campus_id != second_campus_id:
        raise ValidationError(
            {label: f"The selected {label.replace('_', ' ')} is outside the campus scope."}
        )


def _record_update(*, work_order, from_status, to_status, actor, note):
    return WorkOrderUpdate.objects.create(
        institution_id=work_order.institution_id,
        campus_id=work_order.campus_id,
        work_order=work_order,
        actor=actor,
        from_status=from_status,
        to_status=to_status,
        note=note,
        created_by=actor,
        updated_by=actor,
    )


def _sync_request_status(*, request, status, actor):
    request.status = status
    request.updated_by = actor
    request.save(update_fields=["status", "updated_by", "updated_at"])


def create_request(
    *,
    institution,
    campus=None,
    asset=None,
    vehicle=None,
    title,
    description="",
    priority=MaintenanceRequest.Priority.MEDIUM,
    location="",
    requested_by=None,
    actor=None,
    notes="",
):
    source = MaintenanceRequest.Source.MANUAL
    if asset is not None and vehicle is not None:
        raise ValidationError(
            {"vehicle": "A request cannot reference both an asset and a vehicle."}
        )
    if asset is not None:
        _validate_same_institution(asset, institution.id, "asset")
        _validate_compatible_campus(campus_id(campus), asset.campus_id, "asset")
        source = MaintenanceRequest.Source.ASSET
    elif vehicle is not None:
        _validate_same_institution(vehicle, institution.id, "vehicle")
        _validate_compatible_campus(campus_id(campus), vehicle.campus_id, "vehicle")
        source = MaintenanceRequest.Source.VEHICLE
    return MaintenanceRequest.objects.create(
        institution=institution,
        campus=campus,
        source=source,
        asset=asset,
        vehicle=vehicle,
        title=title,
        description=description,
        priority=priority,
        location=location,
        status=MaintenanceRequest.Status.OPEN,
        requested_by=requested_by or actor,
        notes=notes,
        created_by=actor,
        updated_by=actor,
    )


def campus_id(campus):
    return getattr(campus, "id", None)


def _sla_due_at(priority):
    if not getattr(settings, "MAINTENANCE_SLA_ENABLED", False):
        return None
    hours = {
        MaintenanceRequest.Priority.LOW: getattr(
            settings, "MAINTENANCE_SLA_HOURS_LOW", 72
        ),
        MaintenanceRequest.Priority.MEDIUM: getattr(
            settings, "MAINTENANCE_SLA_HOURS_MEDIUM", 24
        ),
        MaintenanceRequest.Priority.HIGH: getattr(
            settings, "MAINTENANCE_SLA_HOURS_HIGH", 8
        ),
        MaintenanceRequest.Priority.URGENT: getattr(
            settings, "MAINTENANCE_SLA_HOURS_URGENT", 2
        ),
    }.get(priority)
    if not hours or hours <= 0:
        return None
    return timezone.now() + timedelta(hours=hours)


def create_work_order(
    *,
    request,
    assigned_to=None,
    vendor="",
    scheduled_at=None,
    estimated_cost=None,
    actor=None,
    notes="",
):
    if request.status in {
        MaintenanceRequest.Status.COMPLETED,
        MaintenanceRequest.Status.CANCELLED,
    }:
        raise ValidationError({"request": "This maintenance request is closed."})
    if hasattr(request, "work_order"):
        raise ValidationError({"request": "A work order already exists for this request."})
    assigned_to = _resolve_employee(assigned_to)
    if assigned_to is not None:
        _validate_same_institution(assigned_to, request.institution_id, "assigned_to")
        _validate_compatible_campus(request.campus_id, assigned_to.campus_id, "assigned_to")
    if request.asset is not None and request.vehicle is not None:
        raise ValidationError(
            {"request": "A request cannot reference both an asset and a vehicle."}
        )
    if request.asset is not None:
        _validate_same_institution(request.asset, request.institution_id, "asset")
        _validate_compatible_campus(request.campus_id, request.asset.campus_id, "asset")
    if request.vehicle is not None:
        _validate_same_institution(request.vehicle, request.institution_id, "vehicle")
        _validate_compatible_campus(request.campus_id, request.vehicle.campus_id, "vehicle")
    if estimated_cost is not None and estimated_cost < 0:
        raise ValidationError({"estimated_cost": "Estimated cost cannot be negative."})

    with transaction.atomic():
        locked_request = MaintenanceRequest.objects.select_for_update().get(pk=request.pk)
        if hasattr(locked_request, "work_order"):
            raise ValidationError(
                {"request": "A work order already exists for this request."}
            )
        status = (
            WorkOrder.Status.ASSIGNED
            if assigned_to is not None
            else WorkOrder.Status.DRAFT
        )
        work_order = WorkOrder.objects.create(
            institution_id=locked_request.institution_id,
            campus_id=locked_request.campus_id,
            request=locked_request,
            asset=locked_request.asset,
            vehicle=locked_request.vehicle,
            title=locked_request.title,
            assigned_to=assigned_to,
            vendor=vendor,
            status=status,
            scheduled_at=scheduled_at,
            estimated_cost=estimated_cost,
            sla_due_at=_sla_due_at(locked_request.priority),
            notes=notes,
            created_by=actor,
            updated_by=actor,
        )
        _record_update(
            work_order=work_order,
            from_status=locked_request.status,
            to_status=status,
            actor=actor,
            note=notes or "Work order created",
        )
        _sync_request_status(
            request=locked_request,
            status=DERIVED_STATUSES[status],
            actor=actor,
        )
        return work_order


def assign_work_order(*, work_order, assigned_to, actor=None, notes=""):
    assigned_to = _resolve_employee(assigned_to)
    if work_order.status not in {
        WorkOrder.Status.DRAFT,
        WorkOrder.Status.ASSIGNED,
    }:
        raise ValidationError({"work_order": "This work order can no longer be assigned."})
    _validate_same_institution(assigned_to, work_order.institution_id, "assigned_to")
    _validate_compatible_campus(work_order.campus_id, assigned_to.campus_id, "assigned_to")
    with transaction.atomic():
        locked = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
        if locked.status not in {WorkOrder.Status.DRAFT, WorkOrder.Status.ASSIGNED}:
            raise ValidationError(
                {"work_order": "This work order can no longer be assigned."}
            )
        before = locked.status
        locked.assigned_to = assigned_to
        locked.status = WorkOrder.Status.ASSIGNED
        locked.updated_by = actor
        locked.save(
            update_fields=["assigned_to", "status", "updated_by", "updated_at"]
        )
        _record_update(
            work_order=locked,
            from_status=before,
            to_status=locked.status,
            actor=actor,
            note=notes or "Work order assigned",
        )
        _sync_request_status(
            request=locked.request,
            status=MaintenanceRequest.Status.APPROVED,
            actor=actor,
        )
        return locked


def start_work_order(*, work_order, actor=None, notes=""):
    if work_order.status != WorkOrder.Status.ASSIGNED:
        raise ValidationError({"work_order": "Only assigned work orders can be started."})
    with transaction.atomic():
        locked = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
        if locked.status != WorkOrder.Status.ASSIGNED:
            raise ValidationError(
                {"work_order": "Only assigned work orders can be started."}
            )
        before = locked.status
        locked.status = WorkOrder.Status.IN_PROGRESS
        locked.started_at = timezone.now()
        locked.updated_by = actor
        locked.save(update_fields=["status", "started_at", "updated_by", "updated_at"])
        _record_update(
            work_order=locked,
            from_status=before,
            to_status=locked.status,
            actor=actor,
            note=notes or "Work order started",
        )
        _sync_request_status(
            request=locked.request,
            status=MaintenanceRequest.Status.IN_PROGRESS,
            actor=actor,
        )
        return locked


def complete_work_order(*, work_order, actor=None, notes="", actual_cost=None):
    if work_order.status not in {
        WorkOrder.Status.ASSIGNED,
        WorkOrder.Status.IN_PROGRESS,
    }:
        raise ValidationError({"work_order": "Only active work orders can be completed."})
    if actual_cost is not None and actual_cost < 0:
        raise ValidationError({"actual_cost": "Actual cost cannot be negative."})
    with transaction.atomic():
        locked = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
        if locked.status not in {
            WorkOrder.Status.ASSIGNED,
            WorkOrder.Status.IN_PROGRESS,
        }:
            raise ValidationError(
                {"work_order": "Only active work orders can be completed."}
            )
        before = locked.status
        locked.status = WorkOrder.Status.COMPLETED
        locked.completed_at = timezone.now()
        if actual_cost is not None:
            locked.actual_cost = actual_cost
        elif locked.actual_cost is None:
            parts_cost = locked.parts_cost
            if parts_cost > 0:
                locked.actual_cost = parts_cost
        if notes:
            locked.notes = f"{locked.notes}\n{notes}".strip()
        locked.updated_by = actor
        locked.save(
            update_fields=[
                "status",
                "completed_at",
                "actual_cost",
                "notes",
                "updated_by",
                "updated_at",
            ]
        )
        journal = post_work_order_to_gl(work_order=locked, actor=actor)
        if journal is not None:
            locked.journal_entry = journal
            locked.save(update_fields=["journal_entry", "updated_at"])
        _record_update(
            work_order=locked,
            from_status=before,
            to_status=locked.status,
            actor=actor,
            note=notes or "Work order completed",
        )
        _sync_request_status(
            request=locked.request,
            status=MaintenanceRequest.Status.COMPLETED,
            actor=actor,
        )
        return locked


def _deliver_provider_dispatch(*, dispatch, work_order):
    delivery = deliver_work_order_dispatch(
        dispatch=dispatch,
        work_order=work_order,
    )
    if delivery is None:
        return dispatch

    dispatch.delivery_attempted_at = timezone.now()
    if delivery["delivered"]:
        dispatch.status = WorkOrderDispatch.Status.DISPATCHED
        dispatch.delivery_error = ""
    else:
        dispatch.status = WorkOrderDispatch.Status.FAILED
        dispatch.delivery_error = delivery.get("error", "")[:1000]
    dispatch.save(
        update_fields=[
            "status",
            "delivery_attempted_at",
            "delivery_error",
            "updated_at",
        ]
    )
    return dispatch


def dispatch_work_order(
    *,
    work_order,
    provider,
    provider_reference="",
    actor=None,
    notes="",
):
    provider = (provider or "").strip()
    provider_reference = (provider_reference or "").strip()
    if not provider:
        raise ValidationError({"provider": "Provider is required."})
    if len(provider) > 150:
        raise ValidationError({"provider": "Provider must be 150 characters or fewer."})
    if len(provider_reference) > 120:
        raise ValidationError(
            {"provider_reference": "Provider reference must be 120 characters or fewer."}
        )

    with transaction.atomic():
        locked = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
        if locked.status not in {
            WorkOrder.Status.ASSIGNED,
            WorkOrder.Status.IN_PROGRESS,
        }:
            raise ValidationError(
                {"work_order": "Only active work orders can be dispatched."}
            )
        existing = getattr(locked, "dispatch", None)
        if existing is not None:
            if (
                existing.provider == provider
                and existing.provider_ref == provider_reference
            ):
                if existing.status != WorkOrderDispatch.Status.FAILED:
                    return existing
                dispatch = existing
            else:
                raise ValidationError(
                    {"work_order": "This work order has already been dispatched."}
                )
        else:
            dispatch = WorkOrderDispatch.objects.create(
                institution_id=locked.institution_id,
                campus_id=locked.campus_id,
                work_order=locked,
                provider=provider,
                provider_ref=provider_reference,
                status=WorkOrderDispatch.Status.DISPATCHED,
                dispatched_at=timezone.now(),
                notes=notes,
                created_by=actor,
                updated_by=actor,
            )
            if not locked.vendor:
                locked.vendor = provider
                locked.updated_by = actor
                locked.save(update_fields=["vendor", "updated_by", "updated_at"])
            _record_update(
                work_order=locked,
                from_status=locked.status,
                to_status=locked.status,
                actor=actor,
                note=notes or f"Dispatched to {provider}",
            )

    return _deliver_provider_dispatch(dispatch=dispatch, work_order=locked)


def acknowledge_work_order_dispatch(
    *, work_order, provider_reference="", actor=None, notes=""
):
    provider_reference = (provider_reference or "").strip()
    if len(provider_reference) > 120:
        raise ValidationError(
            {"provider_reference": "Provider reference must be 120 characters or fewer."}
        )
    with transaction.atomic():
        locked = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
        dispatch = getattr(locked, "dispatch", None)
        if dispatch is None:
            raise ValidationError(
                {"work_order": "This work order has not been dispatched."}
            )
        if dispatch.status == WorkOrderDispatch.Status.ACKNOWLEDGED:
            return dispatch
        dispatch.status = WorkOrderDispatch.Status.ACKNOWLEDGED
        dispatch.acknowledged_at = timezone.now()
        if provider_reference:
            dispatch.provider_ref = provider_reference
        dispatch.notes = f"{dispatch.notes}\n{notes}".strip() if notes else dispatch.notes
        dispatch.updated_by = actor
        dispatch.save(
            update_fields=[
                "status",
                "acknowledged_at",
                "provider_ref",
                "notes",
                "updated_by",
                "updated_at",
            ]
        )
        _record_update(
            work_order=locked,
            from_status=locked.status,
            to_status=locked.status,
            actor=actor,
            note=notes or f"Provider acknowledged dispatch for {dispatch.provider}",
        )
        return dispatch


def verify_maintenance_provider_webhook_signature(*, raw_body, signature):
    secret = str(
        getattr(settings, "MAINTENANCE_PROVIDER_CALLBACK_SECRET", "") or ""
    )
    if not secret or not signature:
        return False
    expected = hmac.new(
        secret.encode("utf-8"), raw_body or b"", hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, str(signature).strip().lower())


def process_maintenance_provider_webhook(*, raw_body, signature, payload):
    if not verify_maintenance_provider_webhook_signature(
        raw_body=raw_body, signature=signature
    ):
        log_event(
            "maintenance.webhook.rejected",
            target_type="maintenance.WorkOrderDispatchEvent",
            target_id=None,
            metadata={"reason": "invalid_signature"},
        )
        raise ValidationError({"detail": "Invalid webhook signature."})
    if not isinstance(payload, dict):
        raise ValidationError({"detail": "The webhook payload must be an object."})

    event_id = str(payload.get("event_id") or "").strip()
    dispatch_id = str(payload.get("dispatch") or "").strip()
    provider = str(payload.get("provider") or "").strip()
    provider_reference = str(payload.get("provider_reference") or "").strip()
    status = str(payload.get("status") or "").strip().lower()
    detail = str(payload.get("detail") or "").strip()
    if not event_id:
        raise ValidationError({"event_id": "An event ID is required."})
    if len(event_id) > 120:
        raise ValidationError({"event_id": "Event ID must be 120 characters or fewer."})
    if not dispatch_id:
        raise ValidationError({"dispatch": "A dispatch ID is required."})
    if status not in MAINTENANCE_PROVIDER_CALLBACK_STATUSES:
        raise ValidationError({"status": "Unsupported callback status."})
    if len(provider) > 150:
        raise ValidationError({"provider": "Provider must be 150 characters or fewer."})
    if len(provider_reference) > 120:
        raise ValidationError(
            {"provider_reference": "Provider reference must be 120 characters or fewer."}
        )
    try:
        dispatch_uuid = UUID(dispatch_id)
    except (AttributeError, TypeError, ValueError):
        raise ValidationError({"dispatch": "Invalid dispatch ID."}) from None

    with transaction.atomic():
        dispatch = (
            WorkOrderDispatch.objects.select_for_update()
            .select_related("work_order")
            .filter(pk=dispatch_uuid)
            .first()
        )
        if dispatch is None:
            raise ValidationError({"dispatch": "Unknown provider dispatch."})
        if provider and provider.casefold() != dispatch.provider.casefold():
            raise ValidationError(
                {"provider": "Provider does not match the dispatch record."}
            )
        event, created = WorkOrderDispatchEvent.objects.get_or_create(
            provider=dispatch.provider,
            event_id=event_id,
            defaults={
                "institution_id": dispatch.institution_id,
                "campus_id": dispatch.campus_id,
                "dispatch": dispatch,
                "status": status,
                "detail": detail,
                "payload": payload,
            },
        )
        if not created:
            return event

        mapped_status = MAINTENANCE_PROVIDER_CALLBACK_STATUSES[status]
        update_fields = []
        if mapped_status == WorkOrderDispatch.Status.ACKNOWLEDGED:
            if dispatch.status != WorkOrderDispatch.Status.ACKNOWLEDGED:
                dispatch.status = WorkOrderDispatch.Status.ACKNOWLEDGED
                dispatch.acknowledged_at = timezone.now()
                update_fields.extend(["status", "acknowledged_at"])
            if provider_reference and dispatch.provider_ref != provider_reference:
                dispatch.provider_ref = provider_reference
                update_fields.append("provider_ref")
            if dispatch.delivery_error:
                dispatch.delivery_error = ""
                update_fields.append("delivery_error")
        else:
            if dispatch.status != WorkOrderDispatch.Status.ACKNOWLEDGED:
                dispatch.status = WorkOrderDispatch.Status.FAILED
                update_fields.append("status")
            error_detail = (detail or "Provider reported failure.")[:1000]
            if dispatch.delivery_error != error_detail:
                dispatch.delivery_error = error_detail
                update_fields.append("delivery_error")
        if update_fields:
            update_fields.append("updated_at")
            dispatch.save(update_fields=update_fields)

        _record_update(
            work_order=dispatch.work_order,
            from_status=dispatch.work_order.status,
            to_status=dispatch.work_order.status,
            actor=None,
            note=detail or f"Provider callback: {status}",
        )
        log_event(
            "maintenance.webhook.received",
            target_type="maintenance.WorkOrderDispatchEvent",
            target_id=event.pk,
            institution_id=dispatch.institution_id,
            campus_id=dispatch.campus_id,
            metadata={
                "provider": dispatch.provider,
                "event_id": event_id,
                "status": status,
                "dispatch_id": str(dispatch.pk),
                "work_order_id": str(dispatch.work_order_id),
            },
        )
    return event


def send_sla_reminders(
    *, queryset=None, now=None, window_minutes=None, actor=None
):
    if not getattr(settings, "MAINTENANCE_SLA_ENABLED", False):
        return []
    now = now or timezone.now()
    if window_minutes is None:
        window_minutes = getattr(
            settings, "MAINTENANCE_SLA_REMINDER_WINDOW_MINUTES", 60
        )
    cutoff = now + timedelta(minutes=max(int(window_minutes), 0))
    base = queryset if queryset is not None else WorkOrder.objects.all()
    reminders = []
    with transaction.atomic():
        work_orders = base.select_for_update(of=("self",)).select_related(
            "institution", "campus", "assigned_to__user"
        ).filter(
            status__in=[WorkOrder.Status.ASSIGNED, WorkOrder.Status.IN_PROGRESS],
            sla_due_at__isnull=False,
            sla_due_at__lte=cutoff,
            sla_reminder_at__isnull=True,
        )
        for work_order in work_orders:
            recipient = (
                getattr(work_order.assigned_to, "user", None)
                if work_order.assigned_to is not None
                else None
            )
            if recipient is None:
                continue
            create_notification(
                actor=actor,
                institution=work_order.institution,
                campus=work_order.campus,
                recipient_user=recipient,
                channel=NotificationTemplate.Channel.IN_APP,
                template_code="maintenance-sla-reminder",
                subject=f"Maintenance SLA reminder: WO-{work_order.pk}",
                body=(
                    f"Work order WO-{work_order.pk} ({work_order.title}) is due "
                    f"at {work_order.sla_due_at.isoformat()}."
                ),
                payload={
                    "work_order_id": str(work_order.pk),
                    "sla_due_at": work_order.sla_due_at.isoformat(),
                    "status": work_order.status,
                },
                send=True,
            )
            work_order.sla_reminder_at = now
            work_order.updated_by = actor
            work_order.save(update_fields=["sla_reminder_at", "updated_by", "updated_at"])
            reminders.append(work_order)
    return reminders


def issue_work_order_part(
    *,
    work_order,
    item,
    store,
    quantity,
    unit_cost=None,
    actor=None,
    notes="",
):
    quantity = Decimal(str(quantity))
    if quantity <= 0:
        raise ValidationError({"quantity": "Quantity must be greater than zero."})
    if unit_cost is not None:
        unit_cost = Decimal(str(unit_cost))
        if unit_cost < 0:
            raise ValidationError({"unit_cost": "Unit cost cannot be negative."})

    with transaction.atomic():
        locked = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
        if locked.status not in {
            WorkOrder.Status.ASSIGNED,
            WorkOrder.Status.IN_PROGRESS,
        }:
            raise ValidationError(
                {"work_order": "Parts can only be issued to active work orders."}
            )
        if not isinstance(item, InventoryItem):
            item = InventoryItem.objects.filter(pk=item).first()
            if item is None:
                raise ValidationError({"item": "Unknown inventory item."})
        if not isinstance(store, Store):
            store = Store.objects.filter(pk=store).first()
            if store is None:
                raise ValidationError({"store": "Unknown inventory store."})
        if item.institution_id != locked.institution_id:
            raise ValidationError({"item": "Item must belong to the work-order institution."})
        if store.institution_id != locked.institution_id:
            raise ValidationError({"store": "Store must belong to the work-order institution."})
        _validate_compatible_campus(locked.campus_id, store.campus_id, "store")
        if not item.is_stock_tracked:
            raise ValidationError({"item": "This item type does not support stock movements."})

        movement = record_stock_movement(
            item=item,
            store=store,
            movement_type=StockMovement.MovementType.ISSUE,
            quantity=quantity,
            unit_cost=unit_cost,
            reference_type="maintenance-work-order",
            reference_id=str(locked.pk),
            reason=notes or f"Part issued to work order {locked.pk}",
            actor=actor,
            institution_id=locked.institution_id,
            campus_id=locked.campus_id or store.campus_id,
        )[0]
        return WorkOrderPartIssue.objects.create(
            institution_id=locked.institution_id,
            campus_id=locked.campus_id or store.campus_id,
            work_order=locked,
            item=item,
            store=store,
            stock_movement=movement,
            quantity=quantity,
            unit_cost=unit_cost,
            issued_at=timezone.now(),
            issued_by=actor,
            notes=notes,
            created_by=actor,
            updated_by=actor,
        )


def cancel_work_order(*, work_order, actor=None, notes=""):
    if work_order.status in {
        WorkOrder.Status.COMPLETED,
        WorkOrder.Status.CANCELLED,
    }:
        raise ValidationError({"work_order": "This work order is already closed."})
    with transaction.atomic():
        locked = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
        if locked.status in {WorkOrder.Status.COMPLETED, WorkOrder.Status.CANCELLED}:
            raise ValidationError({"work_order": "This work order is already closed."})
        before = locked.status
        locked.status = WorkOrder.Status.CANCELLED
        if notes:
            locked.notes = f"{locked.notes}\n{notes}".strip()
        locked.updated_by = actor
        locked.save(update_fields=["status", "notes", "updated_by", "updated_at"])
        _record_update(
            work_order=locked,
            from_status=before,
            to_status=locked.status,
            actor=actor,
            note=notes or "Work order cancelled",
        )
        _sync_request_status(
            request=locked.request,
            status=MaintenanceRequest.Status.CANCELLED,
            actor=actor,
        )
        return locked
