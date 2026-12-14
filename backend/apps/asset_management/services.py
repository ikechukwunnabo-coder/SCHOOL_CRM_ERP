from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounting.services import AccountingError
from apps.procurement.models import GoodsReceivedNoteLine

from .gl_integration import (
    post_depreciation_to_gl,
    post_disposal_proceeds_to_gl,
    post_disposal_to_gl,
)
from .models import (
    Asset,
    AssetAssignment,
    AssetCategory,
    AssetDepreciation,
    AssetDisposalRequest,
    AssetMaintenanceSchedule,
)
from .policy import resolve_asset_accounting_policy


def next_asset_tag(institution):
    prefix = f"AST-{institution.code or 'INS'}"
    sequence = Asset.objects.filter(institution=institution).count() + 1
    return f"{prefix}-{sequence:06d}"[:80]


def create_asset(
    *,
    institution,
    campus=None,
    category,
    name,
    asset_tag=None,
    serial_number="",
    item=None,
    store=None,
    procurement_grn_line=None,
    description="",
    purchase_date=None,
    purchase_cost=None,
    depreciation_method=None,
    useful_life_months=None,
    residual_value=None,
    notes="",
    actor=None,
):
    if (
        depreciation_method is None
        and useful_life_months is None
        and residual_value is None
    ):
        policy = resolve_asset_accounting_policy(institution=institution, campus=campus)
        depreciation_method = policy.depreciation_method
        useful_life_months = policy.useful_life_months
        residual_value = policy.residual_value
    if category.institution_id != institution.pk:
        raise ValidationError({"category": "Category must belong to the asset institution."})
    for related, label in ((item, "item"), (store, "store")):
        if related and related.institution_id != institution.pk:
            raise ValidationError({label: f"The {label} must belong to the asset institution."})
    resolved_tag = asset_tag or next_asset_tag(institution)
    return Asset.objects.create(
        institution=institution,
        campus=campus,
        category=category,
        name=name,
        asset_tag=resolved_tag,
        serial_number=serial_number,
        item=item,
        store=store,
        procurement_grn_line=procurement_grn_line,
        description=description,
        purchase_date=purchase_date,
        purchase_cost=purchase_cost,
        depreciation_method=depreciation_method or Asset.DepreciationMethod.NONE,
        useful_life_months=useful_life_months,
        residual_value=Decimal(str(residual_value or 0)),
        notes=notes,
        created_by=actor,
        updated_by=actor,
    )


def create_assets_from_grn_line(*, grn_line, actor=None):
    existing = list(
        Asset.objects.filter(procurement_grn_line=grn_line).order_by("asset_tag")
    )
    if existing:
        return existing
    if not grn_line.asset_routing_required:
        raise ValidationError({"grn_line": "This GRN line does not require asset routing."})

    quantity = Decimal(str(grn_line.quantity_received))
    if quantity != quantity.to_integral_value():
        raise ValidationError({"quantity_received": "Asset quantities must be whole numbers."})
    count = int(quantity)
    if count <= 0:
        raise ValidationError({"quantity_received": "Asset quantity must be greater than zero."})

    with transaction.atomic():
        locked_line = GoodsReceivedNoteLine.objects.select_for_update().get(pk=grn_line.pk)
        existing = list(
            Asset.objects.filter(procurement_grn_line=locked_line).order_by("asset_tag")
        )
        if existing:
            return existing
        institution = locked_line.institution
        category, _ = AssetCategory.objects.get_or_create(
            institution=institution,
            code="GRN",
            defaults={
                "name": "Procurement Assets",
                "description": "Assets received through procurement GRNs",
                "created_by": actor,
                "updated_by": actor,
            },
        )
        assets = []
        for index in range(count):
            if count == 1:
                display_name = locked_line.item.name
            else:
                display_name = f"{locked_line.item.name} {index + 1}"
            assets.append(
                create_asset(
                    institution=institution,
                    campus=locked_line.grn.campus,
                    category=category,
                    name=display_name,
                    item=locked_line.item,
                    store=locked_line.grn.store,
                    procurement_grn_line=locked_line,
                    purchase_date=locked_line.grn.received_date,
                    purchase_cost=locked_line.unit_cost,
                    description=f"Received through {locked_line.grn.reference}",
                    actor=actor,
                )
            )
        locked_line.asset_routing_completed = True
        locked_line.updated_by = actor
        locked_line.updated_at = timezone.now()
        locked_line.save(
            update_fields=["asset_routing_completed", "updated_by", "updated_at"]
        )
        return assets


def assign_asset(*, asset, assigned_to, actor=None, notes=""):
    with transaction.atomic():
        locked_asset = Asset.objects.select_for_update().get(pk=asset.pk)
        if locked_asset.status in {
            Asset.Status.RETURNED_TO_SUPPLIER,
            Asset.Status.DISPOSED,
            Asset.Status.LOST,
        }:
            raise ValidationError({"asset": "This asset cannot be assigned."})
        if assigned_to.institution_id != locked_asset.institution_id:
            raise ValidationError({"assigned_to": "The user is outside the asset institution."})
        assignment = AssetAssignment.objects.create(
            institution_id=locked_asset.institution_id,
            campus_id=locked_asset.campus_id,
            asset=locked_asset,
            assigned_to=assigned_to,
            assigned_by=actor,
            notes=notes,
            created_by=actor,
            updated_by=actor,
        )
        now = timezone.now()
        Asset.objects.filter(pk=locked_asset.pk).update(
            status=Asset.Status.IN_USE,
            assigned_to=assigned_to,
            assigned_at=now,
            updated_by=actor,
            updated_at=now,
        )
        locked_asset.status = Asset.Status.IN_USE
        locked_asset.assigned_to = assigned_to
        locked_asset.assigned_at = now
    return assignment


def return_asset_to_store(*, asset, actor=None, notes=""):
    with transaction.atomic():
        locked_asset = Asset.objects.select_for_update().get(pk=asset.pk)
        assignment = AssetAssignment.objects.filter(
            asset=locked_asset,
            status=AssetAssignment.Status.ACTIVE,
        ).order_by("-assigned_at").first()
        if not assignment:
            raise ValidationError({"asset": "This asset has no active assignment."})
        now = timezone.now()
        AssetAssignment.objects.filter(pk=assignment.pk).update(
            status=AssetAssignment.Status.RETURNED,
            returned_at=now,
            notes=notes or assignment.notes,
            updated_by=actor,
            updated_at=now,
        )
        Asset.objects.filter(pk=locked_asset.pk).update(
            status=Asset.Status.IN_STORE,
            assigned_to=None,
            assigned_at=None,
            updated_by=actor,
            updated_at=now,
        )
        locked_asset.status = Asset.Status.IN_STORE
        locked_asset.assigned_to = None
        locked_asset.assigned_at = None
    return locked_asset


def dispose_asset(*, asset, reason, actor=None):
    if not reason:
        raise ValidationError({"reason": "A disposal reason is required."})
    with transaction.atomic():
        locked_asset = Asset.objects.select_for_update().get(pk=asset.pk)
        if locked_asset.status in {
            Asset.Status.RETURNED_TO_SUPPLIER,
            Asset.Status.DISPOSED,
        }:
            raise ValidationError({"asset": "This asset cannot be disposed."})
        AssetAssignment.objects.filter(
            asset=locked_asset,
            status=AssetAssignment.Status.ACTIVE,
        ).update(
            status=AssetAssignment.Status.RETURNED,
            returned_at=timezone.now(),
            updated_by=actor,
            updated_at=timezone.now(),
        )
        now = timezone.now()
        Asset.objects.filter(pk=locked_asset.pk).update(
            status=Asset.Status.DISPOSED,
            assigned_to=None,
            assigned_at=None,
            disposal_date=now.date(),
            disposal_reason=reason,
            updated_by=actor,
            updated_at=now,
        )
        locked_asset.status = Asset.Status.DISPOSED
        locked_asset.assigned_to = None
        locked_asset.assigned_at = None
        locked_asset.disposal_date = now.date()
        locked_asset.disposal_reason = reason
    return locked_asset


def record_depreciation(*, asset, period=None, actor=None, notes=""):
    resolved_period = period or timezone.localdate()
    with transaction.atomic():
        locked_asset = Asset.objects.select_for_update().get(pk=asset.pk)
        if locked_asset.depreciation_method != Asset.DepreciationMethod.STRAIGHT_LINE:
            raise ValidationError({"asset": "Straight-line depreciation is not enabled."})
        if locked_asset.status in {
            Asset.Status.RETURNED_TO_SUPPLIER,
            Asset.Status.DISPOSED,
            Asset.Status.LOST,
        }:
            raise ValidationError(
                {"asset": "Returned, disposed, or lost assets cannot be depreciated."}
            )
        if locked_asset.purchase_cost is None or not locked_asset.useful_life_months:
            raise ValidationError(
                {"asset": "Depreciation requires a purchase cost and useful life in months."}
            )
        if AssetDepreciation.objects.filter(
            asset=locked_asset, period=resolved_period
        ).exists():
            raise ValidationError({"period": "Depreciation is already posted for this period."})
        cost = Decimal(str(locked_asset.purchase_cost))
        residual = Decimal(str(locked_asset.residual_value or 0))
        depreciable_base = cost - residual
        if depreciable_base <= 0:
            raise ValidationError({"asset": "Residual value must be below purchase cost."})
        monthly_amount = (depreciable_base / locked_asset.useful_life_months).quantize(
            Decimal("0.01")
        )
        accumulated = Decimal(str(locked_asset.accumulated_depreciation or 0))
        remaining = depreciable_base - accumulated
        if remaining <= 0:
            raise ValidationError({"asset": "This asset is fully depreciated."})
        amount = min(monthly_amount, remaining)
        if amount <= 0:
            raise ValidationError({"asset": "Monthly depreciation rounds to zero."})
        new_accumulated = accumulated + amount
        entry = AssetDepreciation.objects.create(
            institution_id=locked_asset.institution_id,
            asset=locked_asset,
            period=resolved_period,
            method=Asset.DepreciationMethod.STRAIGHT_LINE,
            amount=amount,
            accumulated_depreciation=new_accumulated,
            book_value=cost - new_accumulated,
            posted_by=actor,
            notes=notes,
            created_by=actor,
            updated_by=actor,
        )
        posted_through = locked_asset.depreciation_posted_through
        if posted_through is None or resolved_period > posted_through:
            posted_through = resolved_period
        now = timezone.now()
        Asset.objects.filter(pk=locked_asset.pk).update(
            accumulated_depreciation=new_accumulated,
            depreciation_posted_through=posted_through,
            updated_by=actor,
            updated_at=now,
        )
        locked_asset.accumulated_depreciation = new_accumulated
        locked_asset.depreciation_posted_through = posted_through
        journal = post_depreciation_to_gl(entry=entry, actor=actor)
        if journal is not None:
            AssetDepreciation.objects.filter(pk=entry.pk).update(journal_entry=journal)
            entry.journal_entry = journal
    return entry


def request_disposal(*, asset, reason, actor=None):
    reason = str(reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "A disposal reason is required."})
    with transaction.atomic():
        locked_asset = Asset.objects.select_for_update().get(pk=asset.pk)
        if locked_asset.status in {
            Asset.Status.RETURNED_TO_SUPPLIER,
            Asset.Status.DISPOSED,
            Asset.Status.LOST,
        }:
            raise ValidationError({"asset": "This asset cannot be submitted for disposal."})
        if AssetDisposalRequest.objects.filter(
            asset=locked_asset, status=AssetDisposalRequest.Status.PENDING
        ).exists():
            raise ValidationError({"asset": "A pending disposal request already exists."})
        return AssetDisposalRequest.objects.create(
            institution_id=locked_asset.institution_id,
            campus_id=locked_asset.campus_id,
            asset=locked_asset,
            reason=reason,
            requested_by=actor,
            created_by=actor,
            updated_by=actor,
        )


def reject_disposal_request(*, disposal_request, reason, actor=None):
    reason = str(reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "A rejection reason is required."})
    with transaction.atomic():
        locked = AssetDisposalRequest.objects.select_for_update().get(
            pk=disposal_request.pk
        )
        if locked.status != AssetDisposalRequest.Status.PENDING:
            raise ValidationError({"disposal_request": "Only pending requests can be rejected."})
        now = timezone.now()
        AssetDisposalRequest.objects.filter(pk=locked.pk).update(
            status=AssetDisposalRequest.Status.REJECTED,
            rejection_reason=reason,
            updated_by=actor,
            updated_at=now,
        )
        locked.status = AssetDisposalRequest.Status.REJECTED
        locked.rejection_reason = reason
    return locked


def approve_disposal_request(*, disposal_request, actor=None):
    with transaction.atomic():
        locked = AssetDisposalRequest.objects.select_for_update().get(
            pk=disposal_request.pk
        )
        if locked.status != AssetDisposalRequest.Status.PENDING:
            raise ValidationError({"disposal_request": "Only pending requests can be approved."})
        asset = Asset.objects.select_for_update().get(pk=locked.asset_id)
        if asset.status in {
            Asset.Status.RETURNED_TO_SUPPLIER,
            Asset.Status.DISPOSED,
            Asset.Status.LOST,
        }:
            raise ValidationError({"asset": "This asset cannot be disposed."})
        now = timezone.now()
        AssetDisposalRequest.objects.filter(pk=locked.pk).update(
            status=AssetDisposalRequest.Status.APPROVED,
            approved_by=actor,
            approved_at=now,
            updated_by=actor,
            updated_at=now,
        )
        locked.status = AssetDisposalRequest.Status.APPROVED
        locked.approved_by = actor
        locked.approved_at = now
        disposed_asset = dispose_asset(
            asset=asset, reason=locked.reason, actor=actor
        )
        journal = post_disposal_to_gl(
            asset=disposed_asset, disposal_request=locked, actor=actor
        )
        update_fields = {
            "status": AssetDisposalRequest.Status.DISPOSED,
            "updated_at": timezone.now(),
        }
        if journal is not None:
            update_fields["journal_entry"] = journal
        AssetDisposalRequest.objects.filter(pk=locked.pk).update(**update_fields)
        locked.status = AssetDisposalRequest.Status.DISPOSED
        locked.journal_entry = journal
    return locked


def record_disposal_proceeds(*, disposal_request, proceeds_amount, actor=None):
    try:
        amount = Decimal(str(proceeds_amount))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError(
            {"proceeds_amount": "A valid proceeds amount is required."}
        ) from exc
    if amount <= 0:
        raise ValidationError({"proceeds_amount": "Proceeds must be greater than zero."})
    amount = amount.quantize(Decimal("0.01"))

    with transaction.atomic():
        locked = AssetDisposalRequest.objects.select_for_update().get(
            pk=disposal_request.pk
        )
        if locked.status != AssetDisposalRequest.Status.DISPOSED:
            raise ValidationError(
                {"disposal_request": "Proceeds can only be recorded for a disposed asset."}
            )
        if locked.proceeds_amount is not None:
            if Decimal(str(locked.proceeds_amount)).quantize(Decimal("0.01")) != amount:
                raise ValidationError(
                    {"proceeds_amount": "Proceeds have already been recorded for this disposal."}
                )
            return locked
        now = timezone.now()
        AssetDisposalRequest.objects.filter(pk=locked.pk).update(
            proceeds_amount=amount,
            proceeds_recorded_at=now,
            proceeds_recorded_by=actor,
            updated_by=actor,
            updated_at=now,
        )
        locked.proceeds_amount = amount
        locked.proceeds_recorded_at = now
        locked.proceeds_recorded_by = actor
        locked.updated_by = actor
        locked.updated_at = now
        try:
            journal = post_disposal_proceeds_to_gl(
                disposal_request=locked, actor=actor
            )
        except AccountingError as exc:
            raise ValidationError({"proceeds_amount": str(exc)}) from exc
        if journal is not None:
            AssetDisposalRequest.objects.filter(pk=locked.pk).update(
                proceeds_journal_entry=journal, updated_at=timezone.now()
            )
            locked.proceeds_journal_entry = journal
    return locked


def complete_maintenance(*, schedule, actor=None, notes="", create_next=False, next_date=None):
    if create_next and next_date is None and not schedule.frequency_days:
        raise ValidationError(
            {"next_date": "A next date or frequency is required to schedule follow-up."}
        )
    with transaction.atomic():
        locked = AssetMaintenanceSchedule.objects.select_for_update().get(pk=schedule.pk)
        if locked.status != AssetMaintenanceSchedule.Status.SCHEDULED:
            raise ValidationError({"schedule": "Only scheduled maintenance can be completed."})
        now = timezone.now()
        AssetMaintenanceSchedule.objects.filter(pk=locked.pk).update(
            status=AssetMaintenanceSchedule.Status.COMPLETED,
            completed_at=now,
            completed_by=actor,
            notes=notes or locked.notes,
            updated_by=actor,
            updated_at=now,
        )
        locked.status = AssetMaintenanceSchedule.Status.COMPLETED
        locked.completed_at = now
        locked.completed_by = actor
        locked.notes = notes or locked.notes
        next_schedule = None
        if create_next:
            resolved_next_date = next_date or now.date() + timedelta(days=locked.frequency_days)
            next_schedule = AssetMaintenanceSchedule.objects.create(
                institution_id=locked.institution_id,
                campus_id=locked.campus_id,
                asset=locked.asset,
                title=locked.title,
                scheduled_date=resolved_next_date,
                frequency_days=locked.frequency_days,
                vendor=locked.vendor,
                description=locked.description,
                created_by=actor,
                updated_by=actor,
            )
    return locked, next_schedule
