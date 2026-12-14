from decimal import Decimal
from uuid import uuid4

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import StockBalance, StockCount, StockCountLine, StockMovement

IN_MOVEMENT_TYPES = frozenset(
    {
        StockMovement.MovementType.OPENING,
        StockMovement.MovementType.RECEIPT,
        StockMovement.MovementType.TRANSFER_IN,
        StockMovement.MovementType.RETURN,
    }
)
OUT_MOVEMENT_TYPES = frozenset(
    {
        StockMovement.MovementType.ISSUE,
        StockMovement.MovementType.TRANSFER_OUT,
    }
)
DIRECTION_REQUIRED_TYPES = frozenset(
    {
        StockMovement.MovementType.ADJUSTMENT,
        StockMovement.MovementType.COUNT,
    }
)


def _locked_balance(*, item, store, institution_id, campus_id, actor):
    balance, _ = StockBalance.objects.get_or_create(
        item=item,
        store=store,
        defaults={
            "institution_id": institution_id,
            "campus_id": campus_id,
            "created_by": actor,
            "updated_by": actor,
        },
    )
    return StockBalance.objects.select_for_update().get(pk=balance.pk)


def _apply_balance(*, balance, direction, quantity, actor):
    if direction == StockMovement.Direction.OUT and balance.quantity_on_hand < quantity:
        raise ValidationError({"quantity": "Insufficient stock available."})
    delta = quantity if direction == StockMovement.Direction.IN else -quantity
    next_quantity = balance.quantity_on_hand + delta
    if next_quantity < 0:
        raise ValidationError({"quantity": "Stock balance cannot be negative."})
    StockBalance.objects.filter(pk=balance.pk).update(
        quantity_on_hand=next_quantity,
        updated_by=actor,
        updated_at=timezone.now(),
    )
    balance.quantity_on_hand = next_quantity
    return balance


def _create_movement(
    *,
    item,
    store,
    to_store,
    movement_type,
    direction,
    quantity,
    unit_cost,
    reference_type,
    reference_id,
    reason,
    occurred_at,
    actor,
    institution_id,
    campus_id,
    approved_by,
    reversal_of,
):
    return StockMovement.objects.create(
        institution_id=institution_id,
        campus_id=campus_id,
        item=item,
        store=store,
        to_store=to_store,
        movement_type=movement_type,
        direction=direction,
        quantity=quantity,
        unit_cost=unit_cost,
        reference_type=reference_type,
        reference_id=reference_id,
        reason=reason,
        occurred_at=occurred_at or timezone.now(),
        created_by=actor,
        updated_by=actor,
        approved_by=approved_by,
        reversal_of=reversal_of,
    )


def record_stock_movement(
    *,
    item,
    store,
    movement_type,
    quantity,
    direction=None,
    to_store=None,
    unit_cost=None,
    reference_type="",
    reference_id="",
    reason="",
    occurred_at=None,
    actor=None,
    institution_id=None,
    campus_id=None,
    approved_by=None,
    reversal_of=None,
):
    quantity = Decimal(str(quantity))
    if quantity <= 0:
        raise ValidationError({"quantity": "Quantity must be greater than zero."})
    if not item.is_stock_tracked:
        raise ValidationError({"item": "This item type does not support stock movements."})
    if store.institution_id != item.institution_id:
        raise ValidationError({"store": "Store must belong to the item institution."})
    if movement_type == StockMovement.MovementType.TRANSFER and not to_store:
        raise ValidationError({"to_store": "Transfers require a destination store."})
    if to_store and to_store.institution_id != item.institution_id:
        raise ValidationError(
            {"to_store": "Destination store must belong to the item institution."}
        )
    if to_store and to_store.pk == store.pk:
        raise ValidationError({"to_store": "Source and destination stores must differ."})
    if movement_type not in {choice.value for choice in StockMovement.MovementType}:
        raise ValidationError({"movement_type": "Unsupported stock movement type."})
    if movement_type == StockMovement.MovementType.ADJUSTMENT and (not reason or not approved_by):
        raise ValidationError(
            {
                "reason": "Adjustments require a reason and an approving user.",
                "approved_by": "Adjustments require a reason and an approving user.",
            }
        )
    if movement_type in DIRECTION_REQUIRED_TYPES and direction not in {
        StockMovement.Direction.IN,
        StockMovement.Direction.OUT,
    }:
        raise ValidationError({"direction": "This movement type requires an explicit direction."})
    if movement_type in IN_MOVEMENT_TYPES:
        direction = StockMovement.Direction.IN
    elif movement_type in OUT_MOVEMENT_TYPES:
        direction = StockMovement.Direction.OUT

    resolved_institution_id = institution_id or item.institution_id or store.institution_id
    resolved_campus_id = campus_id or store.campus_id or getattr(actor, "campus_id", None)
    resolved_reference_type = reference_type or f"inventory-{movement_type}"
    resolved_reference_id = reference_id or uuid4().hex

    with transaction.atomic():
        if movement_type == StockMovement.MovementType.TRANSFER:
            source_balance = _locked_balance(
                item=item,
                store=store,
                institution_id=resolved_institution_id,
                campus_id=resolved_campus_id,
                actor=actor,
            )
            _apply_balance(
                balance=source_balance,
                direction=StockMovement.Direction.OUT,
                quantity=quantity,
                actor=actor,
            )
            outbound = _create_movement(
                item=item,
                store=store,
                to_store=to_store,
                movement_type=StockMovement.MovementType.TRANSFER_OUT,
                direction=StockMovement.Direction.OUT,
                quantity=quantity,
                unit_cost=unit_cost,
                reference_type=resolved_reference_type,
                reference_id=resolved_reference_id,
                reason=reason,
                occurred_at=occurred_at,
                actor=actor,
                institution_id=resolved_institution_id,
                campus_id=resolved_campus_id,
                approved_by=approved_by,
                reversal_of=reversal_of,
            )
            destination_campus_id = to_store.campus_id or resolved_campus_id
            destination_balance = _locked_balance(
                item=item,
                store=to_store,
                institution_id=resolved_institution_id,
                campus_id=destination_campus_id,
                actor=actor,
            )
            _apply_balance(
                balance=destination_balance,
                direction=StockMovement.Direction.IN,
                quantity=quantity,
                actor=actor,
            )
            inbound = _create_movement(
                item=item,
                store=to_store,
                to_store=store,
                movement_type=StockMovement.MovementType.TRANSFER_IN,
                direction=StockMovement.Direction.IN,
                quantity=quantity,
                unit_cost=unit_cost,
                reference_type=resolved_reference_type,
                reference_id=resolved_reference_id,
                reason=reason,
                occurred_at=occurred_at,
                actor=actor,
                institution_id=resolved_institution_id,
                campus_id=destination_campus_id,
                approved_by=approved_by,
                reversal_of=reversal_of,
            )
            return [outbound, inbound]

        balance = _locked_balance(
            item=item,
            store=store,
            institution_id=resolved_institution_id,
            campus_id=resolved_campus_id,
            actor=actor,
        )
        _apply_balance(balance=balance, direction=direction, quantity=quantity, actor=actor)
        movement = _create_movement(
            item=item,
            store=store,
            to_store=to_store,
            movement_type=movement_type,
            direction=direction,
            quantity=quantity,
            unit_cost=unit_cost,
            reference_type=resolved_reference_type,
            reference_id=resolved_reference_id,
            reason=reason,
            occurred_at=occurred_at,
            actor=actor,
            institution_id=resolved_institution_id,
            campus_id=resolved_campus_id,
            approved_by=approved_by,
            reversal_of=reversal_of,
        )
        return [movement]


REVERSAL_TYPE_BY_MOVEMENT = {
    StockMovement.MovementType.OPENING: StockMovement.MovementType.ISSUE,
    StockMovement.MovementType.RECEIPT: StockMovement.MovementType.ISSUE,
    StockMovement.MovementType.TRANSFER_IN: StockMovement.MovementType.ISSUE,
    StockMovement.MovementType.RETURN: StockMovement.MovementType.ISSUE,
    StockMovement.MovementType.ISSUE: StockMovement.MovementType.RECEIPT,
    StockMovement.MovementType.TRANSFER_OUT: StockMovement.MovementType.RECEIPT,
}


def _reversal_reference_id(reference_id):
    return f"{reference_id}-reverse"[:80]


def _reversal_targets(movement):
    transfer_types = (
        StockMovement.MovementType.TRANSFER_OUT,
        StockMovement.MovementType.TRANSFER_IN,
    )
    if movement.movement_type not in transfer_types:
        return [movement]
    targets = list(
        StockMovement.objects.filter(
            institution_id=movement.institution_id,
            item_id=movement.item_id,
            reference_id=movement.reference_id,
            movement_type__in=transfer_types,
        ).order_by("movement_type")
    )
    if len(targets) != 2:
        raise ValidationError({"movement": "The linked transfer pair could not be found."})
    return targets


def _reversal_movement_type(target):
    if target.movement_type in {
        StockMovement.MovementType.ADJUSTMENT,
        StockMovement.MovementType.COUNT,
    }:
        if target.direction == StockMovement.Direction.OUT:
            return StockMovement.MovementType.RECEIPT
        return StockMovement.MovementType.ISSUE
    reversal_type = REVERSAL_TYPE_BY_MOVEMENT.get(target.movement_type)
    if not reversal_type:
        raise ValidationError({"movement": "This movement type cannot be reversed."})
    return reversal_type


def _mark_reversed(movements, actor):
    for movement in movements:
        StockMovement.objects.filter(pk=movement.pk).update(
            is_reversed=True,
            updated_by=actor,
            updated_at=timezone.now(),
        )
        movement.is_reversed = True


def reverse_stock_movement(*, movement, reason, approved_by, actor=None):
    if not reason:
        raise ValidationError({"reason": "A reversal reason is required."})
    if not approved_by:
        raise ValidationError({"approved_by": "A reversal approval is required."})
    if movement.is_reversed:
        raise ValidationError({"movement": "This movement has already been reversed."})
    if movement.reversal_of_id:
        raise ValidationError({"movement": "A reversal cannot be reversed."})

    targets = _reversal_targets(movement)
    for target in targets:
        if target.is_reversed or target.reversal_of_id:
            raise ValidationError(
                {"movement": "One or more linked movements were already reversed."}
            )

    reversals = []
    with transaction.atomic():
        for target in targets:
            created = record_stock_movement(
                item=target.item,
                store=target.store,
                movement_type=_reversal_movement_type(target),
                quantity=target.quantity,
                unit_cost=target.unit_cost,
                reference_type="inventory-reversal",
                reference_id=_reversal_reference_id(target.reference_id),
                reason=reason,
                actor=actor,
                institution_id=target.institution_id,
                campus_id=target.campus_id,
                approved_by=approved_by,
                reversal_of=target,
            )
            reversals.extend(created)
        _mark_reversed(targets, actor)
    return reversals


def _stock_count_reconciliation_reference(stock_count):
    return f"stock-count-{stock_count.pk}"[:80]


def complete_stock_count(*, stock_count, approved_by, actor=None, reason=""):
    if not approved_by:
        raise ValidationError({"approved_by": "A reconciliation approval is required."})

    with transaction.atomic():
        locked_count = StockCount.objects.select_for_update().get(pk=stock_count.pk)
        if locked_count.status != StockCount.Status.DRAFT:
            raise ValidationError({"stock_count": "Only draft stock counts can be reconciled."})
        if locked_count.store.institution_id != locked_count.institution_id:
            raise ValidationError({"store": "Store must belong to the stock count institution."})

        lines = list(
            StockCountLine.objects.filter(stock_count=locked_count)
            .select_related("item")
            .select_for_update()
        )
        if not lines:
            raise ValidationError({"lines": "At least one counted line is required."})
        if any(line.counted_quantity is None for line in lines):
            raise ValidationError({"lines": "All lines must have a counted quantity."})

        reference_id = _stock_count_reconciliation_reference(locked_count)
        reason_text = reason or f"Stock count {locked_count.reference or locked_count.pk}"
        campus_id = locked_count.campus_id or locked_count.store.campus_id
        movements = []
        now = timezone.now()

        for line in lines:
            if not line.item.is_stock_tracked:
                raise ValidationError({"item": "This item type does not support stock counts."})
            if line.item.institution_id != locked_count.institution_id:
                raise ValidationError({"item": "Item must belong to the stock count institution."})

            balance = StockBalance.objects.select_for_update().filter(
                item=line.item,
                store=locked_count.store,
            ).first()
            expected_quantity = balance.quantity_on_hand if balance else Decimal("0")
            variance = Decimal(str(line.counted_quantity)) - expected_quantity
            StockCountLine.objects.filter(pk=line.pk).update(
                expected_quantity=expected_quantity,
                is_reconciled=True,
                updated_by=actor,
                updated_at=now,
            )

            if variance == 0:
                continue
            direction = (
                StockMovement.Direction.IN
                if variance > 0
                else StockMovement.Direction.OUT
            )
            movements.extend(
                record_stock_movement(
                    item=line.item,
                    store=locked_count.store,
                    movement_type=StockMovement.MovementType.ADJUSTMENT,
                    direction=direction,
                    quantity=abs(variance),
                    reference_type="inventory-stock-count",
                    reference_id=reference_id,
                    reason=reason_text,
                    actor=actor,
                    institution_id=locked_count.institution_id,
                    campus_id=campus_id,
                    approved_by=approved_by,
                )
            )

        StockCount.objects.filter(pk=locked_count.pk).update(
            status=StockCount.Status.COMPLETED,
            completed_at=now,
            approved_by=approved_by,
            reconciliation_reference_id=reference_id,
            updated_by=actor,
            updated_at=now,
        )
        locked_count.status = StockCount.Status.COMPLETED
        locked_count.completed_at = now
        locked_count.approved_by = approved_by
        locked_count.reconciliation_reference_id = reference_id
    return movements
