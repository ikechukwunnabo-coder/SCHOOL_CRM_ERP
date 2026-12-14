from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.institutions.models import Campus, Institution
from apps.inventory.models import (
    InventoryItem,
    StockBalance,
    StockCount,
    StockCountLine,
    StockMovement,
    Store,
)
from apps.permissions.models import Role, UserRole
from apps.permissions.roles import INSTITUTION_ADMIN, PARENT_GUARDIAN


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def base(db):
    inst = Institution.objects.create(code="INV", name="Inventory Inst")
    other_inst = Institution.objects.create(code="OTH", name="Other Inst")
    campus = Campus.objects.create(institution=inst, code="MAIN", name="Main")
    other_campus = Campus.objects.create(institution=other_inst, code="MAIN", name="Main")
    User = get_user_model()
    admin = User.objects.create_user(
        email="inv-admin@test.com", password="pass12345", institution=inst, campus=campus
    )
    parent = User.objects.create_user(
        email="inv-parent@test.com", password="pass12345", institution=inst, campus=campus
    )
    for role_name in (INSTITUTION_ADMIN, PARENT_GUARDIAN):
        Role.objects.get_or_create(name=role_name, defaults={"is_system": True})
    UserRole.objects.create(user=admin, role=Role.objects.get(name=INSTITUTION_ADMIN))
    UserRole.objects.create(user=parent, role=Role.objects.get(name=PARENT_GUARDIAN))
    return {
        "inst": inst,
        "other_inst": other_inst,
        "campus": campus,
        "other_campus": other_campus,
        "admin": admin,
        "parent": parent,
    }


def make_item(institution, sku, reorder_level=None, item_type=InventoryItem.ItemType.CONSUMABLE):
    return InventoryItem.objects.create(
        institution=institution,
        sku=sku,
        name=f"Item {sku}",
        unit_of_measure="each",
        item_type=item_type,
        reorder_level=reorder_level,
    )


def make_store(institution, campus, code):
    return Store.objects.create(institution=institution, campus=campus, code=code, name=code)


def make_stock_count(api_client, base, store, reference):
    response = api_client.post(
        "/api/v1/inventory/stock-counts/",
        {
            "reference": reference,
            "campus": str(base["campus"].id),
            "store": str(store.id),
            "notes": "Scheduled reconciliation",
        },
        format="json",
    )
    assert response.status_code == 201, response.data
    return StockCount.objects.get(reference=reference)


def add_count_line(api_client, item, stock_count, counted_quantity):
    response = api_client.post(
        "/api/v1/inventory/stock-count-lines/",
        {
            "stock_count": str(stock_count.id),
            "item": str(item.id),
            "counted_quantity": str(counted_quantity),
        },
        format="json",
    )
    assert response.status_code == 201, response.data
    return StockCountLine.objects.get(stock_count=stock_count, item=item)


@pytest.mark.django_db
def test_inventory_item_create_allows_admin(api_client, base):
    api_client.force_authenticate(base["admin"])
    response = api_client.post(
        "/api/v1/inventory/items/",
        {
            "institution": str(base["inst"].id),
            "sku": "PEN-001",
            "name": "Pen",
            "unit_of_measure": "each",
            "item_type": "consumable",
        },
        format="json",
    )
    assert response.status_code == 201
    assert InventoryItem.objects.filter(sku="PEN-001", institution=base["inst"]).exists()


@pytest.mark.django_db
def test_inventory_item_create_denies_parent(api_client, base):
    api_client.force_authenticate(base["parent"])
    response = api_client.post(
        "/api/v1/inventory/items/",
        {
            "institution": str(base["inst"].id),
            "sku": "PEN-002",
            "name": "Pen",
            "unit_of_measure": "each",
            "item_type": "consumable",
        },
        format="json",
    )
    assert response.status_code in {403, 404}
    assert not InventoryItem.objects.filter(sku="PEN-002").exists()


@pytest.mark.django_db
def test_receipt_and_issue_update_stock_balance(api_client, base):
    item = make_item(base["inst"], "PAPER-A4")
    store = make_store(base["inst"], base["campus"], "MAIN")
    api_client.force_authenticate(base["admin"])

    receipt = api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "receipt",
            "quantity": "10.000",
        },
        format="json",
    )
    assert receipt.status_code == 201
    assert StockBalance.objects.get(item=item, store=store).quantity_on_hand == Decimal("10.000")
    assert StockMovement.objects.filter(item=item, movement_type="receipt").count() == 1

    issue = api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "issue",
            "quantity": "3.000",
        },
        format="json",
    )
    assert issue.status_code == 201
    assert StockBalance.objects.get(item=item, store=store).quantity_on_hand == Decimal("7.000")
    assert StockMovement.objects.filter(item=item, movement_type="issue").count() == 1


@pytest.mark.django_db
def test_issue_beyond_available_stock_is_denied(api_client, base):
    item = make_item(base["inst"], "CHALK")
    store = make_store(base["inst"], base["campus"], "STORE-A")
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "issue",
            "quantity": "100.000",
        },
        format="json",
    )
    assert response.status_code == 400
    assert StockMovement.objects.filter(item=item).count() == 0
    assert not StockBalance.objects.filter(item=item, store=store).exists()


@pytest.mark.django_db
def test_transfer_creates_paired_movements_and_updates_both_balances(api_client, base):
    item = make_item(base["inst"], "NOTEBOOK")
    source = make_store(base["inst"], base["campus"], "SOURCE")
    destination = make_store(base["inst"], base["campus"], "DEST")
    api_client.force_authenticate(base["admin"])

    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(source.id),
            "movement_type": "receipt",
            "quantity": "8.000",
        },
        format="json",
    )
    response = api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(source.id),
            "to_store": str(destination.id),
            "movement_type": "transfer",
            "quantity": "5.000",
        },
        format="json",
    )
    assert response.status_code == 201
    assert StockBalance.objects.get(item=item, store=source).quantity_on_hand == Decimal("3.000")
    destination_balance = StockBalance.objects.get(item=item, store=destination)
    assert destination_balance.quantity_on_hand == Decimal("5.000")
    movements = StockMovement.objects.filter(
        item=item, movement_type__in=("transfer_out", "transfer_in")
    )
    assert movements.count() == 2
    assert len({movement.reference_id for movement in movements}) == 1


@pytest.mark.django_db
def test_low_stock_returns_items_at_or_below_reorder_level(api_client, base):
    low_item = make_item(base["inst"], "LOW", reorder_level=Decimal("5.000"))
    high_item = make_item(base["inst"], "HIGH", reorder_level=Decimal("5.000"))
    store = make_store(base["inst"], base["campus"], "LOW-STORE")
    api_client.force_authenticate(base["admin"])
    for item, quantity in ((low_item, "4.000"), (high_item, "10.000")):
        api_client.post(
            "/api/v1/inventory/stock-movements/",
            {
                "item": str(item.id),
                "store": str(store.id),
                "movement_type": "receipt",
                "quantity": quantity,
            },
            format="json",
        )

    response = api_client.get("/api/v1/inventory/items/low_stock/")
    assert response.status_code == 200
    skus = [row["sku"] for row in response.data]
    assert "LOW" in skus
    assert "HIGH" not in skus


@pytest.mark.django_db
def test_cross_institution_item_retrieve_is_denied(api_client, base):
    foreign_item = make_item(base["other_inst"], "FOREIGN")
    api_client.force_authenticate(base["admin"])
    response = api_client.get(f"/api/v1/inventory/items/{foreign_item.id}/")
    assert response.status_code in {403, 404}


@pytest.mark.django_db
def test_adjustment_requires_reason_and_approval(api_client, base):
    item = make_item(base["inst"], "ADJUST")
    store = make_store(base["inst"], base["campus"], "ADJ-STORE")
    api_client.force_authenticate(base["admin"])
    response = api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "adjustment",
            "direction": "in",
            "quantity": "1.000",
        },
        format="json",
    )
    assert response.status_code == 400
    assert StockMovement.objects.filter(item=item).count() == 0


@pytest.mark.django_db
def test_movement_store_outside_campus_scope_is_denied(api_client, base):
    item = make_item(base["inst"], "CAMPUS-CHECK")
    store = make_store(base["inst"], base["other_campus"], "OTHER-CAMPUS")
    api_client.force_authenticate(base["admin"])
    response = api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "receipt",
            "quantity": "1.000",
        },
        format="json",
    )
    assert response.status_code in {403, 404}
    assert StockMovement.objects.filter(item=item).count() == 0
    assert StockBalance.objects.filter(item=item, store=store).count() == 0


@pytest.mark.django_db
def test_reverse_receipt_restores_balance_and_links_reversal(api_client, base):
    item = make_item(base["inst"], "RECEIPT-REV")
    store = make_store(base["inst"], base["campus"], "RECEIPT-REV-STORE")
    api_client.force_authenticate(base["admin"])
    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "receipt",
            "quantity": "10.000",
        },
        format="json",
    )
    original = StockMovement.objects.get(item=item, movement_type="receipt")

    response = api_client.post(
        f"/api/v1/inventory/stock-movements/{original.id}/reverse/",
        {"reason": "Supplier returned damaged stock", "approved_by": str(base["admin"].id)},
        format="json",
    )
    assert response.status_code == 201
    original.refresh_from_db()
    assert original.is_reversed is True
    assert StockBalance.objects.get(item=item, store=store).quantity_on_hand == Decimal("0.000")
    reversal = StockMovement.objects.get(reversal_of=original)
    assert reversal.movement_type == StockMovement.MovementType.ISSUE
    assert reversal.reason == "Supplier returned damaged stock"


@pytest.mark.django_db
def test_reverse_transfer_restores_both_balances(api_client, base):
    item = make_item(base["inst"], "TRANSFER-REV")
    source = make_store(base["inst"], base["campus"], "REV-SOURCE")
    destination = make_store(base["inst"], base["campus"], "REV-DEST")
    api_client.force_authenticate(base["admin"])
    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(source.id),
            "movement_type": "receipt",
            "quantity": "8.000",
        },
        format="json",
    )
    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(source.id),
            "to_store": str(destination.id),
            "movement_type": "transfer",
            "quantity": "5.000",
        },
        format="json",
    )
    outbound = StockMovement.objects.get(item=item, movement_type="transfer_out")

    response = api_client.post(
        f"/api/v1/inventory/stock-movements/{outbound.id}/reverse/",
        {"reason": "Wrong destination store", "approved_by": str(base["admin"].id)},
        format="json",
    )
    assert response.status_code == 201
    assert StockBalance.objects.get(item=item, store=source).quantity_on_hand == Decimal("8.000")
    destination_balance = StockBalance.objects.get(item=item, store=destination)
    assert destination_balance.quantity_on_hand == Decimal("0.000")
    reversed_ids = set(
        StockMovement.objects.filter(item=item, is_reversed=True).values_list("id", flat=True)
    )
    assert reversed_ids == {
        outbound.id,
        StockMovement.objects.get(item=item, movement_type="transfer_in").id,
    }
    assert StockMovement.objects.filter(reversal_of__isnull=False).count() == 2


@pytest.mark.django_db
def test_second_reversal_is_denied(api_client, base):
    item = make_item(base["inst"], "DOUBLE-REV")
    store = make_store(base["inst"], base["campus"], "DOUBLE-REV-STORE")
    api_client.force_authenticate(base["admin"])
    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "receipt",
            "quantity": "2.000",
        },
        format="json",
    )
    original = StockMovement.objects.get(item=item, movement_type="receipt")
    first = api_client.post(
        f"/api/v1/inventory/stock-movements/{original.id}/reverse/",
        {"reason": "Initial reversal", "approved_by": str(base["admin"].id)},
        format="json",
    )
    assert first.status_code == 201

    second = api_client.post(
        f"/api/v1/inventory/stock-movements/{original.id}/reverse/",
        {"reason": "Duplicate reversal", "approved_by": str(base["admin"].id)},
        format="json",
    )
    assert second.status_code == 400
    assert StockMovement.objects.filter(reversal_of=original).count() == 1


@pytest.mark.django_db
def test_reversal_requires_reason_and_approval(api_client, base):
    item = make_item(base["inst"], "REV-RULES")
    store = make_store(base["inst"], base["campus"], "REV-RULES-STORE")
    api_client.force_authenticate(base["admin"])
    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "receipt",
            "quantity": "1.000",
        },
        format="json",
    )
    movement = StockMovement.objects.get(item=item, movement_type="receipt")

    missing_reason = api_client.post(
        f"/api/v1/inventory/stock-movements/{movement.id}/reverse/",
        {"approved_by": str(base["admin"].id)},
        format="json",
    )
    assert missing_reason.status_code == 400

    missing_approval = api_client.post(
        f"/api/v1/inventory/stock-movements/{movement.id}/reverse/",
        {"reason": "Missing approval"},
        format="json",
    )
    assert missing_approval.status_code == 400
    assert StockMovement.objects.filter(reversal_of__isnull=False).count() == 0


@pytest.mark.django_db
def test_parent_cannot_reverse_stock_movement(api_client, base):
    item = make_item(base["inst"], "REV-DENY")
    store = make_store(base["inst"], base["campus"], "REV-DENY-STORE")
    api_client.force_authenticate(base["admin"])
    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "receipt",
            "quantity": "1.000",
        },
        format="json",
    )
    movement = StockMovement.objects.get(item=item, movement_type="receipt")

    api_client.force_authenticate(base["parent"])
    response = api_client.post(
        f"/api/v1/inventory/stock-movements/{movement.id}/reverse/",
        {"reason": "Unauthorized", "approved_by": str(base["parent"].id)},
        format="json",
    )
    assert response.status_code in {403, 404}
    assert StockMovement.objects.filter(reversal_of__isnull=False).count() == 0


@pytest.mark.django_db
def test_stock_count_line_snapshots_expected_balance(api_client, base):
    item = make_item(base["inst"], "COUNT-SNAPSHOT")
    store = make_store(base["inst"], base["campus"], "COUNT-SNAPSHOT-STORE")
    api_client.force_authenticate(base["admin"])
    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "receipt",
            "quantity": "5.000",
        },
        format="json",
    )
    stock_count = make_stock_count(api_client, base, store, "COUNT-SNAPSHOT-1")

    line = add_count_line(api_client, item, stock_count, "5.000")
    assert line.expected_quantity == Decimal("5.000")
    assert line.counted_quantity == Decimal("5.000")
    assert line.variance == Decimal("0.000")


@pytest.mark.django_db
def test_complete_stock_count_posts_positive_adjustment(api_client, base):
    item = make_item(base["inst"], "COUNT-IN")
    store = make_store(base["inst"], base["campus"], "COUNT-IN-STORE")
    api_client.force_authenticate(base["admin"])
    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "receipt",
            "quantity": "5.000",
        },
        format="json",
    )
    stock_count = make_stock_count(api_client, base, store, "COUNT-IN-1")
    add_count_line(api_client, item, stock_count, "7.000")

    response = api_client.post(
        f"/api/v1/inventory/stock-counts/{stock_count.id}/complete/",
        {"approved_by": str(base["admin"].id), "reason": "Annual count"},
        format="json",
    )
    assert response.status_code == 201
    stock_count.refresh_from_db()
    line = StockCountLine.objects.get(stock_count=stock_count, item=item)
    assert stock_count.status == StockCount.Status.COMPLETED
    assert stock_count.approved_by_id == base["admin"].id
    assert line.is_reconciled is True
    assert StockBalance.objects.get(item=item, store=store).quantity_on_hand == Decimal("7.000")
    movement = StockMovement.objects.get(
        movement_type=StockMovement.MovementType.ADJUSTMENT,
        reference_type="inventory-stock-count",
    )
    assert movement.direction == StockMovement.Direction.IN
    assert movement.quantity == Decimal("2.000")
    assert movement.reference_id == f"stock-count-{stock_count.pk}"


@pytest.mark.django_db
def test_complete_stock_count_posts_negative_adjustment(api_client, base):
    item = make_item(base["inst"], "COUNT-OUT")
    store = make_store(base["inst"], base["campus"], "COUNT-OUT-STORE")
    api_client.force_authenticate(base["admin"])
    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "receipt",
            "quantity": "5.000",
        },
        format="json",
    )
    stock_count = make_stock_count(api_client, base, store, "COUNT-OUT-1")
    add_count_line(api_client, item, stock_count, "3.000")

    response = api_client.post(
        f"/api/v1/inventory/stock-counts/{stock_count.id}/complete/",
        {"approved_by": str(base["admin"].id), "reason": "Annual count"},
        format="json",
    )
    assert response.status_code == 201
    assert StockBalance.objects.get(item=item, store=store).quantity_on_hand == Decimal("3.000")
    movement = StockMovement.objects.get(
        movement_type=StockMovement.MovementType.ADJUSTMENT,
        reference_type="inventory-stock-count",
    )
    assert movement.direction == StockMovement.Direction.OUT
    assert movement.quantity == Decimal("2.000")


@pytest.mark.django_db
def test_second_stock_count_completion_is_denied(api_client, base):
    item = make_item(base["inst"], "COUNT-DOUBLE")
    store = make_store(base["inst"], base["campus"], "COUNT-DOUBLE-STORE")
    api_client.force_authenticate(base["admin"])
    api_client.post(
        "/api/v1/inventory/stock-movements/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "movement_type": "receipt",
            "quantity": "4.000",
        },
        format="json",
    )
    stock_count = make_stock_count(api_client, base, store, "COUNT-DOUBLE-1")
    add_count_line(api_client, item, stock_count, "4.000")
    approval = {"approved_by": str(base["admin"].id), "reason": "Annual count"}

    first = api_client.post(
        f"/api/v1/inventory/stock-counts/{stock_count.id}/complete/",
        approval,
        format="json",
    )
    second = api_client.post(
        f"/api/v1/inventory/stock-counts/{stock_count.id}/complete/",
        approval,
        format="json",
    )
    assert first.status_code == 200
    assert second.status_code == 400
    assert StockMovement.objects.filter(reference_type="inventory-stock-count").count() == 0


@pytest.mark.django_db
def test_completed_stock_count_rejects_new_lines(api_client, base):
    item = make_item(base["inst"], "COUNT-LOCKED")
    store = make_store(base["inst"], base["campus"], "COUNT-LOCKED-STORE")
    api_client.force_authenticate(base["admin"])
    stock_count = make_stock_count(api_client, base, store, "COUNT-LOCKED-1")
    add_count_line(api_client, item, stock_count, "0.000")
    complete = api_client.post(
        f"/api/v1/inventory/stock-counts/{stock_count.id}/complete/",
        {"approved_by": str(base["admin"].id), "reason": "Empty stock"},
        format="json",
    )
    assert complete.status_code == 200

    other_item = make_item(base["inst"], "COUNT-LATE")
    response = api_client.post(
        "/api/v1/inventory/stock-count-lines/",
        {
            "stock_count": str(stock_count.id),
            "item": str(other_item.id),
            "counted_quantity": "1.000",
        },
        format="json",
    )
    assert response.status_code == 400
    assert StockCountLine.objects.filter(stock_count=stock_count).count() == 1


@pytest.mark.django_db
def test_parent_cannot_create_stock_count(api_client, base):
    store = make_store(base["inst"], base["campus"], "COUNT-DENY-STORE")
    api_client.force_authenticate(base["parent"])
    response = api_client.post(
        "/api/v1/inventory/stock-counts/",
        {
            "reference": "COUNT-DENY-1",
            "campus": str(base["campus"].id),
            "store": str(store.id),
        },
        format="json",
    )
    assert response.status_code in {403, 404}
    assert StockCount.objects.count() == 0
