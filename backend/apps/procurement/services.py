from decimal import Decimal
from uuid import uuid4

from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.asset_management.models import Asset
from apps.inventory.models import InventoryItem, StockMovement
from apps.inventory.services import record_stock_movement

from .models import (
    GoodsReceivedNote,
    GoodsReceivedNoteLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequisition,
    SupplierQuotation,
    SupplierQuotationLine,
    SupplierReturn,
    SupplierReturnAsset,
    SupplierReturnLine,
)


def _refresh_order_total(order, actor=None):
    total = Decimal("0")
    for line in order.lines.all():
        total += line.quantity * line.unit_cost
    PurchaseOrder.objects.filter(pk=order.pk).update(
        total_amount=total,
        updated_by=actor,
        updated_at=timezone.now(),
    )
    order.total_amount = total


def create_purchase_order_from_quotation(
    *, quotation, reference="", order_date=None, actor=None, notes=""
):
    with transaction.atomic():
        locked = SupplierQuotation.objects.select_for_update().get(pk=quotation.pk)
        if locked.status != SupplierQuotation.Status.ACCEPTED:
            raise ValidationError({"quotation": "Only accepted quotations can create orders."})
        if not locked.supplier.is_active:
            raise ValidationError({"quotation": "Orders cannot be created for inactive suppliers."})
        if locked.requisition_id:
            requisition = PurchaseRequisition.objects.get(pk=locked.requisition_id)
            if requisition.status != PurchaseRequisition.Status.APPROVED:
                raise ValidationError(
                    {"quotation": "Only quotations for approved requisitions can create orders."}
                )
        existing = PurchaseOrder.objects.filter(quotation=locked).order_by("pk").first()
        if existing:
            return existing
        lines = list(SupplierQuotationLine.objects.filter(quotation=locked))
        if not lines:
            raise ValidationError({"quotation": "A quotation needs at least one line."})
        resolved_reference = reference or f"PO-{locked.reference}-{uuid4().hex[:4]}"
        if PurchaseOrder.objects.filter(
            institution_id=locked.institution_id, reference=resolved_reference
        ).exists():
            raise ValidationError({"reference": "This purchase order reference is already used."})
        order = PurchaseOrder.objects.create(
            institution_id=locked.institution_id,
            campus_id=locked.campus_id,
            supplier=locked.supplier,
            requisition_id=locked.requisition_id,
            quotation=locked,
            reference=resolved_reference,
            order_date=order_date or timezone.localdate(),
            notes=notes or locked.notes,
            created_by=actor,
            updated_by=actor,
        )
        for line in lines:
            PurchaseOrderLine.objects.create(
                institution_id=locked.institution_id,
                order=order,
                item=line.item,
                quantity=line.quantity,
                unit_cost=line.unit_cost,
                notes=line.notes,
                created_by=actor,
                updated_by=actor,
            )
        _refresh_order_total(order, actor)
    return order


def _validate_transition_user(user, actor=None):
    if user is None:
        raise ValidationError({"user": "A user is required for this transition."})
    if actor and not actor.is_superuser and user.institution_id != actor.institution_id:
        raise ValidationError({"user": "The user is outside your institution scope."})


def submit_requisition(*, requisition, actor=None, notes=""):
    with transaction.atomic():
        locked = PurchaseRequisition.objects.select_for_update().get(pk=requisition.pk)
        if locked.status != PurchaseRequisition.Status.DRAFT:
            raise ValidationError({"requisition": "Only draft requisitions can be submitted."})
        if not locked.lines.exists():
            raise ValidationError({"requisition": "A requisition needs at least one line."})
        now = timezone.now()
        PurchaseRequisition.objects.filter(pk=locked.pk).update(
            status=PurchaseRequisition.Status.SUBMITTED,
            submitted_by=actor,
            submitted_at=now,
            notes=notes or locked.notes,
            updated_by=actor,
            updated_at=now,
        )
        locked.status = PurchaseRequisition.Status.SUBMITTED
        locked.submitted_by = actor
        locked.submitted_at = now
        locked.notes = notes or locked.notes
    return locked


def approve_requisition(*, requisition, approved_by, actor=None, notes=""):
    _validate_transition_user(approved_by, actor)
    with transaction.atomic():
        locked = PurchaseRequisition.objects.select_for_update().get(pk=requisition.pk)
        if locked.status != PurchaseRequisition.Status.SUBMITTED:
            raise ValidationError({"requisition": "Only submitted requisitions can be approved."})
        if locked.requested_by_id and locked.requested_by_id == approved_by.pk:
            raise ValidationError({"approved_by": "The requester cannot approve this requisition."})
        now = timezone.now()
        PurchaseRequisition.objects.filter(pk=locked.pk).update(
            status=PurchaseRequisition.Status.APPROVED,
            approved_by=approved_by,
            approved_at=now,
            rejected_by=None,
            rejected_at=None,
            decision_notes=notes or "",
            updated_by=actor,
            updated_at=now,
        )
        locked.status = PurchaseRequisition.Status.APPROVED
        locked.approved_by = approved_by
        locked.approved_at = now
        locked.rejected_by = None
        locked.rejected_at = None
        locked.decision_notes = notes or ""
    return locked


def reject_requisition(*, requisition, rejected_by, actor=None, notes=""):
    _validate_transition_user(rejected_by, actor)
    with transaction.atomic():
        locked = PurchaseRequisition.objects.select_for_update().get(pk=requisition.pk)
        if locked.status != PurchaseRequisition.Status.SUBMITTED:
            raise ValidationError({"requisition": "Only submitted requisitions can be rejected."})
        if not notes:
            raise ValidationError({"notes": "A rejection reason is required."})
        now = timezone.now()
        PurchaseRequisition.objects.filter(pk=locked.pk).update(
            status=PurchaseRequisition.Status.REJECTED,
            rejected_by=rejected_by,
            rejected_at=now,
            approved_by=None,
            approved_at=None,
            decision_notes=notes,
            updated_by=actor,
            updated_at=now,
        )
        locked.status = PurchaseRequisition.Status.REJECTED
        locked.rejected_by = rejected_by
        locked.rejected_at = now
        locked.approved_by = None
        locked.approved_at = None
        locked.decision_notes = notes
    return locked


def receive_quotation(*, quotation, actor=None, notes=""):
    with transaction.atomic():
        locked = SupplierQuotation.objects.select_for_update().get(pk=quotation.pk)
        if locked.status != SupplierQuotation.Status.DRAFT:
            raise ValidationError({"quotation": "Only draft quotations can be marked received."})
        if not locked.lines.exists():
            raise ValidationError({"quotation": "A quotation needs at least one line."})
        now = timezone.now()
        SupplierQuotation.objects.filter(pk=locked.pk).update(
            status=SupplierQuotation.Status.RECEIVED,
            received_by=actor,
            received_at=now,
            notes=notes or locked.notes,
            updated_by=actor,
            updated_at=now,
        )
        locked.status = SupplierQuotation.Status.RECEIVED
        locked.received_by = actor
        locked.received_at = now
        locked.notes = notes or locked.notes
    return locked


def accept_quotation(*, quotation, accepted_by, actor=None, notes=""):
    _validate_transition_user(accepted_by, actor)
    with transaction.atomic():
        locked = SupplierQuotation.objects.select_for_update().get(pk=quotation.pk)
        if locked.status != SupplierQuotation.Status.RECEIVED:
            raise ValidationError({"quotation": "Only received quotations can be accepted."})
        if not locked.supplier.is_active:
            raise ValidationError(
                {"quotation": "Quotations from inactive suppliers cannot be accepted."}
            )
        if locked.requisition_id:
            locked_requisition = PurchaseRequisition.objects.get(pk=locked.requisition_id)
            if locked_requisition.status != PurchaseRequisition.Status.APPROVED:
                raise ValidationError(
                    {"quotation": "Only quotations for approved requisitions can be accepted."}
                )
            accepted_exists = (
                SupplierQuotation.objects.filter(requisition_id=locked.requisition_id)
                .exclude(pk=locked.pk)
                .filter(status=SupplierQuotation.Status.ACCEPTED)
                .exists()
            )
            if accepted_exists:
                raise ValidationError(
                    {
                        "quotation": (
                            "Another quotation has already been accepted for this requisition."
                        )
                    }
                )
        now = timezone.now()
        SupplierQuotation.objects.filter(pk=locked.pk).update(
            status=SupplierQuotation.Status.ACCEPTED,
            accepted_by=accepted_by,
            accepted_at=now,
            rejected_by=None,
            rejected_at=None,
            decision_notes=notes or "",
            updated_by=actor,
            updated_at=now,
        )
        locked.status = SupplierQuotation.Status.ACCEPTED
        locked.accepted_by = accepted_by
        locked.accepted_at = now
        locked.rejected_by = None
        locked.rejected_at = None
        locked.decision_notes = notes or ""
    return locked


def reject_quotation(*, quotation, rejected_by, actor=None, notes=""):
    _validate_transition_user(rejected_by, actor)
    with transaction.atomic():
        locked = SupplierQuotation.objects.select_for_update().get(pk=quotation.pk)
        if locked.status not in {
            SupplierQuotation.Status.DRAFT,
            SupplierQuotation.Status.RECEIVED,
        }:
            raise ValidationError(
                {"quotation": "Only draft or received quotations can be rejected."}
            )
        if not notes:
            raise ValidationError({"notes": "A rejection reason is required."})
        now = timezone.now()
        SupplierQuotation.objects.filter(pk=locked.pk).update(
            status=SupplierQuotation.Status.REJECTED,
            rejected_by=rejected_by,
            rejected_at=now,
            accepted_by=None,
            accepted_at=None,
            decision_notes=notes,
            updated_by=actor,
            updated_at=now,
        )
        locked.status = SupplierQuotation.Status.REJECTED
        locked.rejected_by = rejected_by
        locked.rejected_at = now
        locked.accepted_by = None
        locked.accepted_at = None
        locked.decision_notes = notes
    return locked


def approve_purchase_order(*, order, approved_by, actor=None):
    if not approved_by:
        raise ValidationError({"approved_by": "An approval user is required."})
    with transaction.atomic():
        locked_order = PurchaseOrder.objects.select_for_update().get(pk=order.pk)
        if locked_order.status not in {
            PurchaseOrder.Status.DRAFT,
            PurchaseOrder.Status.SUBMITTED,
        }:
            raise ValidationError({"order": "Only draft or submitted orders can be approved."})
        now = timezone.now()
        _refresh_order_total(locked_order, actor)
        PurchaseOrder.objects.filter(pk=locked_order.pk).update(
            status=PurchaseOrder.Status.APPROVED,
            approved_by=approved_by,
            approved_at=now,
            updated_by=actor,
            updated_at=now,
        )
        locked_order.status = PurchaseOrder.Status.APPROVED
        locked_order.approved_by = approved_by
        locked_order.approved_at = now
    return locked_order


def validate_receipt_lines(order, lines):
    if not lines:
        raise ValidationError({"lines": "At least one received line is required."})
    order_line_ids = []
    for line in lines:
        order_line = line["order_line"]
        if order_line.order_id != order.pk:
            raise ValidationError({"lines": "All lines must belong to the purchase order."})
        order_line_ids.append(order_line.pk)
    if len(order_line_ids) != len(set(order_line_ids)):
        raise ValidationError({"lines": "Duplicate order lines are not allowed."})


def receive_goods(
    *,
    order,
    store,
    lines,
    actor=None,
    received_by=None,
    reference="",
    received_date=None,
    notes="",
):
    validate_receipt_lines(order, lines)
    if store.institution_id != order.institution_id:
        raise ValidationError({"store": "Store must belong to the purchase order institution."})
    resolved_reference = reference or uuid4().hex[:12]
    resolved_received_by = received_by or actor

    with transaction.atomic():
        locked_order = PurchaseOrder.objects.select_for_update().get(pk=order.pk)
        if locked_order.status not in {
            PurchaseOrder.Status.APPROVED,
            PurchaseOrder.Status.ORDERED,
        }:
            raise ValidationError(
                {"order": "Only approved or ordered purchase orders can be received."}
            )
        locked_lines = {
            line.pk: line
            for line in PurchaseOrderLine.objects.filter(order=locked_order).select_for_update()
        }
        grn = GoodsReceivedNote.objects.create(
            institution_id=locked_order.institution_id,
            campus_id=locked_order.campus_id or store.campus_id,
            purchase_order=locked_order,
            store=store,
            reference=resolved_reference,
            received_date=received_date or timezone.localdate(),
            received_by=resolved_received_by,
            inventory_reference_id=resolved_reference,
            notes=notes,
            created_by=actor,
            updated_by=actor,
        )
        now = timezone.now()

        for entry in lines:
            order_line = locked_lines[entry["order_line"].pk]
            quantity = Decimal(str(entry["quantity_received"]))
            outstanding = order_line.quantity - order_line.received_quantity
            if quantity <= 0:
                raise ValidationError(
                    {"quantity_received": "Received quantity must be greater than zero."}
                )
            if quantity > outstanding:
                raise ValidationError(
                    {"quantity_received": "Received quantity exceeds the outstanding quantity."}
                )
            item = order_line.item
            if item.institution_id != locked_order.institution_id:
                raise ValidationError(
                    {"item": "Item must belong to the purchase order institution."}
                )

            unit_cost = entry.get("unit_cost")
            unit_cost = order_line.unit_cost if unit_cost is None else Decimal(str(unit_cost))
            if unit_cost < 0:
                raise ValidationError({"unit_cost": "Unit cost cannot be negative."})

            asset_routing_required = item.item_type in {
                InventoryItem.ItemType.ASSET_CONTROLLED,
            }
            movement_reference = ""
            if item.is_stock_tracked:
                movements = record_stock_movement(
                    item=item,
                    store=store,
                    movement_type="receipt",
                    quantity=quantity,
                    unit_cost=unit_cost,
                    reference_type="procurement-grn",
                    reference_id=resolved_reference,
                    reason=f"Goods received against {locked_order.reference}",
                    actor=actor,
                    institution_id=locked_order.institution_id,
                    campus_id=grn.campus_id,
                )
                movement_reference = movements[0].reference_id

            grn_line = GoodsReceivedNoteLine.objects.create(
                institution_id=locked_order.institution_id,
                grn=grn,
                order_line=order_line,
                item=item,
                quantity_received=quantity,
                unit_cost=unit_cost,
                inventory_movement_reference_id=movement_reference,
                asset_routing_required=asset_routing_required,
                notes=entry.get("notes", ""),
                created_by=actor,
                updated_by=actor,
            )
            if asset_routing_required:
                from apps.asset_management.services import create_assets_from_grn_line

                create_assets_from_grn_line(grn_line=grn_line, actor=actor)
            PurchaseOrderLine.objects.filter(pk=order_line.pk).update(
                received_quantity=order_line.received_quantity + quantity,
                updated_by=actor,
                updated_at=now,
            )

        all_received = not PurchaseOrderLine.objects.filter(order=locked_order).exclude(
            received_quantity__gte=F("quantity")
        ).exists()
        next_status = (
            PurchaseOrder.Status.RECEIVED if all_received else PurchaseOrder.Status.ORDERED
        )
        PurchaseOrder.objects.filter(pk=locked_order.pk).update(
            status=next_status,
            updated_by=actor,
            updated_at=now,
        )
        locked_order.status = next_status
    return grn


def validate_supplier_return_lines(grn, lines):
    if not lines:
        raise ValidationError({"lines": "At least one return line is required."})
    grn_line_ids = []
    for line in lines:
        grn_line = line["grn_line"]
        if grn_line.grn_id != grn.pk:
            raise ValidationError({"lines": "All lines must belong to the goods received note."})
        grn_line_ids.append(grn_line.pk)
    if len(grn_line_ids) != len(set(grn_line_ids)):
        raise ValidationError({"lines": "Duplicate GRN lines are not allowed."})


def create_supplier_return(
    *,
    grn,
    lines,
    actor=None,
    returned_by=None,
    reference="",
    returned_date=None,
    notes="",
):
    validate_supplier_return_lines(grn, lines)
    resolved_reference = reference or uuid4().hex[:12]
    resolved_returned_by = returned_by or actor
    with transaction.atomic():
        locked_grn = GoodsReceivedNote.objects.select_for_update().get(pk=grn.pk)
        if locked_grn.status != GoodsReceivedNote.Status.POSTED:
            raise ValidationError({"grn": "Only posted goods received notes can be returned."})
        if SupplierReturn.objects.filter(
            institution_id=locked_grn.institution_id, reference=resolved_reference
        ).exists():
            raise ValidationError({"reference": "This supplier return reference is already used."})
        locked_grn_lines = {
            line.pk: line
            for line in GoodsReceivedNoteLine.objects.filter(grn=locked_grn).select_for_update()
        }
        supplier_return = SupplierReturn.objects.create(
            institution_id=locked_grn.institution_id,
            campus_id=locked_grn.campus_id or locked_grn.store.campus_id,
            grn=locked_grn,
            reference=resolved_reference,
            returned_date=returned_date or timezone.localdate(),
            returned_by=resolved_returned_by,
            notes=notes,
            created_by=actor,
            updated_by=actor,
        )
        now = timezone.now()
        for entry in lines:
            grn_line = locked_grn_lines[entry["grn_line"].pk]
            quantity = Decimal(str(entry["quantity_returned"]))
            if quantity <= 0:
                raise ValidationError({"quantity_returned": "Return quantity must be positive."})
            item = grn_line.item
            if item.institution_id != locked_grn.institution_id:
                raise ValidationError(
                    {"item": "Item must belong to the goods received note institution."}
                )
            asset_ids = [asset.pk for asset in entry.get("asset_ids", [])]
            if grn_line.asset_routing_required:
                if not grn_line.asset_routing_completed:
                    raise ValidationError(
                        {"grn_line": "Asset routing must be completed before asset returns."}
                    )
                if not asset_ids:
                    raise ValidationError(
                        {"asset_ids": "Asset-controlled returns require asset IDs."}
                    )
                if len(asset_ids) != len(set(asset_ids)):
                    raise ValidationError({"asset_ids": "Duplicate assets are not allowed."})
                if quantity != quantity.to_integral_value():
                    raise ValidationError(
                        {
                            "quantity_returned": (
                                "Asset-controlled return quantities must be whole numbers."
                            )
                        }
                    )
                if int(quantity) != len(asset_ids):
                    raise ValidationError(
                        {
                            "quantity_returned": (
                                "Return quantity must match the number of selected assets."
                            )
                        }
                    )
                assets = list(
                    Asset.objects.select_for_update().filter(
                        pk__in=asset_ids,
                        procurement_grn_line=grn_line,
                    )
                )
                if len(assets) != len(asset_ids):
                    raise ValidationError(
                        {"asset_ids": "All assets must belong to the GRN line."}
                    )
                if any(asset.status != Asset.Status.IN_STORE for asset in assets):
                    raise ValidationError(
                        {
                            "asset_ids": (
                                "Only assets currently in store can be returned to a supplier."
                            )
                        }
                    )
                if SupplierReturnAsset.objects.filter(asset_id__in=asset_ids).exists():
                    raise ValidationError(
                        {"asset_ids": "One or more assets have already been returned."}
                    )
                unit_cost = entry.get("unit_cost")
                unit_cost = grn_line.unit_cost if unit_cost is None else Decimal(str(unit_cost))
                if unit_cost < 0:
                    raise ValidationError({"unit_cost": "Unit cost cannot be negative."})
                return_line = SupplierReturnLine.objects.create(
                    institution_id=locked_grn.institution_id,
                    supplier_return=supplier_return,
                    grn_line=grn_line,
                    item=item,
                    quantity_returned=quantity,
                    unit_cost=unit_cost,
                    inventory_movement_reference_id="",
                    notes=entry.get("notes", ""),
                    created_by=actor,
                    updated_by=actor,
                )
                for asset in assets:
                    SupplierReturnAsset.objects.create(
                        institution_id=locked_grn.institution_id,
                        supplier_return_line=return_line,
                        asset=asset,
                        created_by=actor,
                        updated_by=actor,
                    )
                    Asset.objects.filter(pk=asset.pk).update(
                        status=Asset.Status.RETURNED_TO_SUPPLIER,
                        assigned_to=None,
                        assigned_at=None,
                        updated_by=actor,
                        updated_at=now,
                    )
                continue
            if asset_ids:
                raise ValidationError(
                    {
                        "asset_ids": (
                            "Asset IDs are only valid for asset-controlled GRN lines."
                        )
                    }
                )
            if not item.is_stock_tracked:
                raise ValidationError(
                    {
                        "grn_line": (
                            "Only stock-managed or asset-controlled GRN lines can be returned "
                            "to a supplier."
                        )
                    }
                )
            already_returned = SupplierReturnLine.objects.filter(grn_line=grn_line).aggregate(
                total=Sum("quantity_returned")
            )["total"] or Decimal("0")
            outstanding = grn_line.quantity_received - already_returned
            if quantity > outstanding:
                raise ValidationError(
                    {"quantity_returned": "Return quantity exceeds the outstanding quantity."}
                )
            unit_cost = entry.get("unit_cost")
            unit_cost = grn_line.unit_cost if unit_cost is None else Decimal(str(unit_cost))
            if unit_cost < 0:
                raise ValidationError({"unit_cost": "Unit cost cannot be negative."})
            movements = record_stock_movement(
                item=item,
                store=locked_grn.store,
                movement_type=StockMovement.MovementType.ISSUE,
                quantity=quantity,
                unit_cost=unit_cost,
                reference_type="procurement-supplier-return",
                reference_id=resolved_reference,
                reason=f"Supplier return against {locked_grn.reference}",
                actor=actor,
                institution_id=locked_grn.institution_id,
                campus_id=supplier_return.campus_id,
            )
            SupplierReturnLine.objects.create(
                institution_id=locked_grn.institution_id,
                supplier_return=supplier_return,
                grn_line=grn_line,
                item=item,
                quantity_returned=quantity,
                unit_cost=unit_cost,
                inventory_movement_reference_id=movements[0].reference_id,
                notes=entry.get("notes", ""),
                created_by=actor,
                updated_by=actor,
            )
    return supplier_return
