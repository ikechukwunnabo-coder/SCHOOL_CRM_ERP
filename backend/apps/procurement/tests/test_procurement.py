from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.asset_management.models import Asset
from apps.institutions.models import Campus, Institution
from apps.inventory.models import InventoryItem, StockBalance, StockMovement, Store
from apps.permissions.models import Role, UserRole
from apps.permissions.roles import INSTITUTION_ADMIN, PARENT_GUARDIAN, PRINCIPAL
from apps.procurement.models import (
    GoodsReceivedNote,
    GoodsReceivedNoteLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequisition,
    PurchaseRequisitionLine,
    Supplier,
    SupplierQuotation,
    SupplierQuotationLine,
    SupplierReturn,
    SupplierReturnAsset,
    SupplierReturnLine,
)


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def base(db):
    inst = Institution.objects.create(code="PROC", name="Procurement Inst")
    campus = Campus.objects.create(institution=inst, code="MAIN", name="Main")
    User = get_user_model()
    admin = User.objects.create_user(
        email="proc-admin@test.com", password="pass12345", institution=inst, campus=campus
    )
    parent = User.objects.create_user(
        email="proc-parent@test.com", password="pass12345", institution=inst, campus=campus
    )
    approver = User.objects.create_user(
        email="proc-approver@test.com", password="pass12345", institution=inst, campus=campus
    )
    for role_name in (INSTITUTION_ADMIN, PARENT_GUARDIAN, PRINCIPAL):
        Role.objects.get_or_create(name=role_name, defaults={"is_system": True})
    UserRole.objects.create(user=admin, role=Role.objects.get(name=INSTITUTION_ADMIN))
    UserRole.objects.create(user=parent, role=Role.objects.get(name=PARENT_GUARDIAN))
    UserRole.objects.create(user=approver, role=Role.objects.get(name=PRINCIPAL))
    return {
        "inst": inst,
        "campus": campus,
        "admin": admin,
        "parent": parent,
        "approver": approver,
    }


def make_item(base, sku, item_type=InventoryItem.ItemType.CONSUMABLE):
    return InventoryItem.objects.create(
        institution=base["inst"],
        sku=sku,
        name=f"Item {sku}",
        unit_of_measure="each",
        item_type=item_type,
    )


def make_store(base, code):
    return Store.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        code=code,
        name=code,
    )


def make_supplier(base, code="SUP-1"):
    return Supplier.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        code=code,
        name=f"Supplier {code}",
    )


def make_requisition(
    base, reference, requested_by=None, status=PurchaseRequisition.Status.DRAFT
):
    return PurchaseRequisition.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        reference=reference,
        requested_by=requested_by or base["admin"],
        status=status,
    )


def make_requisition_line(requisition, item, quantity="2.000"):
    return PurchaseRequisitionLine.objects.create(
        institution=requisition.institution,
        requisition=requisition,
        item=item,
        quantity=Decimal(quantity),
        estimated_unit_cost=Decimal("10.00"),
    )


def make_quotation(
    base, supplier, reference, requisition=None, status=SupplierQuotation.Status.DRAFT
):
    return SupplierQuotation.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        supplier=supplier,
        requisition=requisition,
        reference=reference,
        status=status,
    )


def make_quotation_line(quotation, item, quantity="2.000", unit_cost="9.00"):
    return SupplierQuotationLine.objects.create(
        institution=quotation.institution,
        quotation=quotation,
        item=item,
        quantity=Decimal(quantity),
        unit_cost=Decimal(unit_cost),
    )


def make_order(base, supplier, reference, quantity, unit_cost, item=None):
    order = PurchaseOrder.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        supplier=supplier,
        reference=reference,
        status=PurchaseOrder.Status.APPROVED,
        approved_by=base["admin"],
    )
    line = PurchaseOrderLine.objects.create(
        institution=base["inst"],
        order=order,
        item=item or make_item(base, f"{reference}-ITEM"),
        quantity=Decimal(str(quantity)),
        unit_cost=Decimal(str(unit_cost)),
    )
    return order, line


def receipt_payload(store, order_line, quantity, reference, unit_cost=None):
    line = {"order_line": str(order_line.id), "quantity_received": str(quantity)}
    if unit_cost is not None:
        line["unit_cost"] = str(unit_cost)
    return {
        "store": str(store.id),
        "reference": reference,
        "notes": "Received by API test",
        "lines": [line],
    }


@pytest.mark.django_db
def test_supplier_create_allows_admin_and_denies_parent(api_client, base):
    api_client.force_authenticate(base["admin"])
    response = api_client.post(
        "/api/v1/procurement/suppliers/",
        {"code": "SUP-NEW", "name": "New Supplier", "email": "sales@example.com"},
        format="json",
    )
    assert response.status_code == 201
    assert Supplier.objects.filter(code="SUP-NEW").exists()

    api_client.force_authenticate(base["parent"])
    denied = api_client.post(
        "/api/v1/procurement/suppliers/",
        {"code": "SUP-DENY", "name": "Denied Supplier"},
        format="json",
    )
    assert denied.status_code in {403, 404}
    assert not Supplier.objects.filter(code="SUP-DENY").exists()


@pytest.mark.django_db
def test_purchase_order_approve_sets_status_and_total(api_client, base):
    supplier = make_supplier(base)
    order = PurchaseOrder.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        supplier=supplier,
        reference="PO-APPROVE",
        status=PurchaseOrder.Status.DRAFT,
    )
    PurchaseOrderLine.objects.create(
        institution=base["inst"],
        order=order,
        item=make_item(base, "PO-APPROVE-ITEM"),
        quantity=Decimal("3.000"),
        unit_cost=Decimal("20.00"),
    )
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        f"/api/v1/procurement/purchase-orders/{order.id}/approve/",
        {"approved_by": str(base["admin"].id)},
        format="json",
    )
    assert response.status_code == 200
    order.refresh_from_db()
    assert order.status == PurchaseOrder.Status.APPROVED
    assert order.approved_by_id == base["admin"].id
    assert order.total_amount == Decimal("60.00")


@pytest.mark.django_db
def test_receive_goods_posts_inventory_receipt(api_client, base):
    supplier = make_supplier(base)
    store = make_store(base, "PROC-STORE")
    item = make_item(base, "PROC-CONSUMABLE")
    order, line = make_order(base, supplier, "PO-RECEIVE", "10.000", "5.00", item)
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        f"/api/v1/procurement/purchase-orders/{order.id}/receive/",
        receipt_payload(store, line, "4.000", "GRN-RECEIVE"),
        format="json",
    )
    assert response.status_code == 201
    grn = GoodsReceivedNote.objects.get(reference="GRN-RECEIVE")
    grn_line = GoodsReceivedNoteLine.objects.get(grn=grn)
    assert grn_line.asset_routing_required is False
    assert grn_line.inventory_movement_reference_id == "GRN-RECEIVE"
    line.refresh_from_db()
    assert line.received_quantity == Decimal("4.000")
    order.refresh_from_db()
    assert order.status == PurchaseOrder.Status.ORDERED
    movement = StockMovement.objects.get(
        reference_type="procurement-grn", reference_id="GRN-RECEIVE"
    )
    assert movement.movement_type == StockMovement.MovementType.RECEIPT
    assert movement.quantity == Decimal("4.000")
    assert StockBalance.objects.get(item=item, store=store).quantity_on_hand == Decimal("4.000")


@pytest.mark.django_db
def test_final_receipt_marks_order_received(api_client, base):
    supplier = make_supplier(base)
    store = make_store(base, "PROC-FINAL-STORE")
    order, line = make_order(base, supplier, "PO-FINAL", "4.000", "2.00")
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        f"/api/v1/procurement/purchase-orders/{order.id}/receive/",
        receipt_payload(store, line, "4.000", "GRN-FINAL"),
        format="json",
    )
    assert response.status_code == 201
    order.refresh_from_db()
    assert order.status == PurchaseOrder.Status.RECEIVED


@pytest.mark.django_db
def test_asset_controlled_receipt_skips_stock_movement(api_client, base):
    supplier = make_supplier(base)
    store = make_store(base, "PROC-ASSET-STORE")
    item = make_item(base, "PROC-ASSET", InventoryItem.ItemType.ASSET_CONTROLLED)
    order, line = make_order(base, supplier, "PO-ASSET", "1.000", "900.00", item)
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        f"/api/v1/procurement/purchase-orders/{order.id}/receive/",
        receipt_payload(store, line, "1.000", "GRN-ASSET"),
        format="json",
    )
    assert response.status_code == 201
    grn_line = GoodsReceivedNoteLine.objects.get(grn__reference="GRN-ASSET")
    assert grn_line.asset_routing_required is True
    assert grn_line.asset_routing_completed is True
    assert grn_line.inventory_movement_reference_id == ""
    assert not StockMovement.objects.filter(reference_id="GRN-ASSET").exists()
    assert not StockBalance.objects.filter(item=item, store=store).exists()
    assert Asset.objects.filter(procurement_grn_line=grn_line).count() == 1


@pytest.mark.django_db
def test_receipt_above_outstanding_quantity_is_denied(api_client, base):
    supplier = make_supplier(base)
    store = make_store(base, "PROC-OVER-STORE")
    order, line = make_order(base, supplier, "PO-OVER", "2.000", "5.00")
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        f"/api/v1/procurement/purchase-orders/{order.id}/receive/",
        receipt_payload(store, line, "3.000", "GRN-OVER"),
        format="json",
    )
    assert response.status_code == 400
    assert not GoodsReceivedNote.objects.filter(reference="GRN-OVER").exists()
    assert not StockMovement.objects.filter(reference_id="GRN-OVER").exists()


@pytest.mark.django_db
def test_requisition_submit_and_approve_enforce_transitions(api_client, base):
    requisition = make_requisition(base, "REQ-SUBMIT-APPROVE")
    make_requisition_line(requisition, make_item(base, "REQ-SUBMIT-ITEM"))
    api_client.force_authenticate(base["admin"])

    submitted = api_client.post(
        f"/api/v1/procurement/requisitions/{requisition.id}/submit/",
        {"notes": "Ready for approval"},
        format="json",
    )
    assert submitted.status_code == 200
    requisition.refresh_from_db()
    assert requisition.status == PurchaseRequisition.Status.SUBMITTED
    assert requisition.submitted_by_id == base["admin"].id

    approved = api_client.post(
        f"/api/v1/procurement/requisitions/{requisition.id}/approve/",
        {"approved_by": str(base["approver"].id), "notes": "Approved for purchasing"},
        format="json",
    )
    assert approved.status_code == 200
    requisition.refresh_from_db()
    assert requisition.status == PurchaseRequisition.Status.APPROVED
    assert requisition.approved_by_id == base["approver"].id
    assert requisition.approved_at is not None

    duplicate = api_client.post(
        f"/api/v1/procurement/requisitions/{requisition.id}/approve/",
        {"approved_by": str(base["approver"].id)},
        format="json",
    )
    assert duplicate.status_code == 400


@pytest.mark.django_db
def test_requisition_self_approval_and_parent_transition_are_denied(api_client, base):
    requisition = make_requisition(base, "REQ-SELF-APPROVE")
    make_requisition_line(requisition, make_item(base, "REQ-SELF-ITEM"))

    api_client.force_authenticate(base["parent"])
    parent_submit = api_client.post(
        f"/api/v1/procurement/requisitions/{requisition.id}/submit/", {}, format="json"
    )
    assert parent_submit.status_code in {403, 404}

    api_client.force_authenticate(base["admin"])
    submitted = api_client.post(
        f"/api/v1/procurement/requisitions/{requisition.id}/submit/", {}, format="json"
    )
    assert submitted.status_code == 200

    self_approve = api_client.post(
        f"/api/v1/procurement/requisitions/{requisition.id}/approve/",
        {"approved_by": str(base["admin"].id)},
        format="json",
    )
    assert self_approve.status_code == 400
    requisition.refresh_from_db()
    assert requisition.status == PurchaseRequisition.Status.SUBMITTED


@pytest.mark.django_db
def test_requisition_rejection_requires_reason(api_client, base):
    requisition = make_requisition(base, "REQ-REJECT")
    make_requisition_line(requisition, make_item(base, "REQ-REJECT-ITEM"))
    api_client.force_authenticate(base["admin"])
    assert (
        api_client.post(
            f"/api/v1/procurement/requisitions/{requisition.id}/submit/", {}, format="json"
        ).status_code
        == 200
    )

    missing_reason = api_client.post(
        f"/api/v1/procurement/requisitions/{requisition.id}/reject/",
        {"rejected_by": str(base["approver"].id), "notes": ""},
        format="json",
    )
    assert missing_reason.status_code == 400

    rejected = api_client.post(
        f"/api/v1/procurement/requisitions/{requisition.id}/reject/",
        {"rejected_by": str(base["approver"].id), "notes": "Budget unavailable"},
        format="json",
    )
    assert rejected.status_code == 200
    requisition.refresh_from_db()
    assert requisition.status == PurchaseRequisition.Status.REJECTED
    assert requisition.rejected_by_id == base["approver"].id
    assert requisition.decision_notes == "Budget unavailable"


@pytest.mark.django_db
def test_quotation_acceptance_requires_received_status_and_approved_requisition(
    api_client, base
):
    supplier = make_supplier(base, "SUP-QUOTE")
    requisition = make_requisition(
        base, "REQ-QUOTE", status=PurchaseRequisition.Status.SUBMITTED
    )
    make_requisition_line(requisition, make_item(base, "REQ-QUOTE-ITEM"))
    quotation = make_quotation(base, supplier, "QUOTE-ONE", requisition)
    make_quotation_line(quotation, make_item(base, "QUOTE-ONE-ITEM"))
    api_client.force_authenticate(base["admin"])

    premature = api_client.post(
        f"/api/v1/procurement/quotations/{quotation.id}/accept/",
        {"accepted_by": str(base["approver"].id)},
        format="json",
    )
    assert premature.status_code == 400

    approved = api_client.post(
        f"/api/v1/procurement/requisitions/{requisition.id}/approve/",
        {"approved_by": str(base["approver"].id)},
        format="json",
    )
    assert approved.status_code == 200

    received = api_client.post(
        f"/api/v1/procurement/quotations/{quotation.id}/receive/",
        {"notes": "Received by email"},
        format="json",
    )
    assert received.status_code == 200
    quotation.refresh_from_db()
    assert quotation.status == SupplierQuotation.Status.RECEIVED

    accepted = api_client.post(
        f"/api/v1/procurement/quotations/{quotation.id}/accept/",
        {"accepted_by": str(base["approver"].id), "notes": "Best value"},
        format="json",
    )
    assert accepted.status_code == 200
    quotation.refresh_from_db()
    assert quotation.status == SupplierQuotation.Status.ACCEPTED
    assert quotation.accepted_by_id == base["approver"].id
    assert quotation.accepted_at is not None

    second = make_quotation(base, supplier, "QUOTE-TWO", requisition)
    make_quotation_line(second, make_item(base, "QUOTE-TWO-ITEM"))
    assert (
        api_client.post(
            f"/api/v1/procurement/quotations/{second.id}/receive/", {}, format="json"
        ).status_code
        == 200
    )
    duplicate = api_client.post(
        f"/api/v1/procurement/quotations/{second.id}/accept/",
        {"accepted_by": str(base["approver"].id)},
        format="json",
    )
    assert duplicate.status_code == 400


@pytest.mark.django_db
def test_purchase_order_created_once_from_accepted_quotation(api_client, base):
    requisition = make_requisition(
        base,
        "REQ-QUOTE-ORDER",
        status=PurchaseRequisition.Status.APPROVED,
    )
    make_requisition_line(requisition, make_item(base, "REQ-QUOTE-ORDER-ITEM"))
    supplier = make_supplier(base, "SUP-QUOTE-ORDER")
    quotation = make_quotation(
        base,
        supplier,
        "QUOTE-ORDER",
        requisition,
        status=SupplierQuotation.Status.ACCEPTED,
    )
    make_quotation_line(
        quotation, make_item(base, "QUOTE-ORDER-ITEM"), quantity="2.000", unit_cost="9.00"
    )
    api_client.force_authenticate(base["admin"])

    first = api_client.post(
        f"/api/v1/procurement/quotations/{quotation.id}/create-purchase-order/",
        {"reference": "PO-FROM-QUOTE"},
        format="json",
    )
    assert first.status_code == 201
    order = PurchaseOrder.objects.get(reference="PO-FROM-QUOTE")
    assert order.quotation_id == quotation.id
    assert order.requisition_id == requisition.id
    assert order.status == PurchaseOrder.Status.DRAFT
    assert order.total_amount == Decimal("18.00")
    assert order.lines.count() == 1

    duplicate = api_client.post(
        f"/api/v1/procurement/quotations/{quotation.id}/create-purchase-order/",
        {"reference": "PO-FROM-QUOTE"},
        format="json",
    )
    assert duplicate.status_code == 201
    assert PurchaseOrder.objects.filter(quotation=quotation).count() == 1


@pytest.mark.django_db
def test_purchase_order_creation_requires_accepted_quotation(api_client, base):
    supplier = make_supplier(base, "SUP-QUOTE-DRAFT")
    quotation = make_quotation(base, supplier, "QUOTE-DRAFT-ORDER")
    make_quotation_line(quotation, make_item(base, "QUOTE-DRAFT-ORDER-ITEM"))
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        f"/api/v1/procurement/quotations/{quotation.id}/create-purchase-order/",
        {},
        format="json",
    )
    assert response.status_code == 400
    assert not PurchaseOrder.objects.filter(quotation=quotation).exists()


@pytest.mark.django_db
def test_supplier_return_posts_outbound_stock_movement_and_limits_quantity(api_client, base):
    supplier = make_supplier(base, "SUP-RETURN")
    store = make_store(base, "RETURN-STORE")
    item = make_item(base, "RETURN-ITEM")
    order, line = make_order(base, supplier, "PO-RETURN", "10.000", "5.00", item)
    api_client.force_authenticate(base["admin"])
    received = api_client.post(
        f"/api/v1/procurement/purchase-orders/{order.id}/receive/",
        receipt_payload(store, line, "10.000", "GRN-RETURN"),
        format="json",
    )
    assert received.status_code == 201
    grn = GoodsReceivedNote.objects.get(reference="GRN-RETURN")
    grn_line = GoodsReceivedNoteLine.objects.get(grn=grn)

    returned = api_client.post(
        f"/api/v1/procurement/grns/{grn.id}/return/",
        {
            "reference": "RET-ONE",
            "lines": [{"grn_line": str(grn_line.id), "quantity_returned": "3.000"}],
        },
        format="json",
    )
    assert returned.status_code == 201
    supplier_return = SupplierReturn.objects.get(reference="RET-ONE")
    return_line = SupplierReturnLine.objects.get(supplier_return=supplier_return)
    assert return_line.quantity_returned == Decimal("3.000")
    assert return_line.inventory_movement_reference_id == "RET-ONE"
    assert StockBalance.objects.get(item=item, store=store).quantity_on_hand == Decimal("7.000")
    movement = StockMovement.objects.get(
        reference_type="procurement-supplier-return", reference_id="RET-ONE"
    )
    assert movement.movement_type == StockMovement.MovementType.ISSUE
    assert movement.direction == StockMovement.Direction.OUT

    over_return = api_client.post(
        f"/api/v1/procurement/grns/{grn.id}/return/",
        {
            "reference": "RET-OVER",
            "lines": [{"grn_line": str(grn_line.id), "quantity_returned": "8.000"}],
        },
        format="json",
    )
    assert over_return.status_code == 400
    assert not SupplierReturn.objects.filter(reference="RET-OVER").exists()


@pytest.mark.django_db
def test_supplier_return_returns_serialized_assets_and_denies_duplicates(api_client, base):
    supplier = make_supplier(base, "SUP-ASSET-RETURN")
    store = make_store(base, "ASSET-RETURN-STORE")
    item = make_item(base, "ASSET-RETURN-ITEM", InventoryItem.ItemType.ASSET_CONTROLLED)
    order, line = make_order(base, supplier, "PO-ASSET-RETURN", "2.000", "900.00", item)
    api_client.force_authenticate(base["admin"])
    received = api_client.post(
        f"/api/v1/procurement/purchase-orders/{order.id}/receive/",
        receipt_payload(store, line, "2.000", "GRN-ASSET-RETURN"),
        format="json",
    )
    assert received.status_code == 201
    grn = GoodsReceivedNote.objects.get(reference="GRN-ASSET-RETURN")
    grn_line = GoodsReceivedNoteLine.objects.get(grn=grn)
    assets = list(
        Asset.objects.filter(procurement_grn_line=grn_line).order_by("asset_tag")
    )
    assert len(assets) == 2
    assert all(asset.status == Asset.Status.IN_STORE for asset in assets)

    returned = api_client.post(
        f"/api/v1/procurement/grns/{grn.id}/return/",
        {
            "reference": "RET-ASSET-ONE",
            "lines": [
                {
                    "grn_line": str(grn_line.id),
                    "quantity_returned": "1.000",
                    "asset_ids": [str(assets[0].id)],
                }
            ],
        },
        format="json",
    )
    assert returned.status_code == 201
    supplier_return = SupplierReturn.objects.get(reference="RET-ASSET-ONE")
    return_line = SupplierReturnLine.objects.get(supplier_return=supplier_return)
    assert return_line.quantity_returned == Decimal("1.000")
    assert return_line.inventory_movement_reference_id == ""
    assert SupplierReturnAsset.objects.filter(
        supplier_return_line=return_line, asset=assets[0]
    ).exists()
    assert not StockMovement.objects.filter(reference_id="RET-ASSET-ONE").exists()
    assets[0].refresh_from_db()
    assets[1].refresh_from_db()
    assert assets[0].status == Asset.Status.RETURNED_TO_SUPPLIER
    assert assets[1].status == Asset.Status.IN_STORE
    reassign = api_client.post(
        f"/api/v1/assets/assets/{assets[0].id}/assign/",
        {"assigned_to": str(base["admin"].id)},
        format="json",
    )
    assert reassign.status_code == 400

    line_response = api_client.get(
        f"/api/v1/procurement/supplier-return-lines/{return_line.id}/"
    )
    assert line_response.status_code == 200
    assert line_response.data["returned_assets"][0]["asset_tag"] == assets[0].asset_tag

    duplicate = api_client.post(
        f"/api/v1/procurement/grns/{grn.id}/return/",
        {
            "reference": "RET-ASSET-DUP",
            "lines": [
                {
                    "grn_line": str(grn_line.id),
                    "quantity_returned": "1.000",
                    "asset_ids": [str(assets[0].id)],
                }
            ],
        },
        format="json",
    )
    assert duplicate.status_code == 400
    assert not SupplierReturn.objects.filter(reference="RET-ASSET-DUP").exists()

    quantity_mismatch = api_client.post(
        f"/api/v1/procurement/grns/{grn.id}/return/",
        {
            "reference": "RET-ASSET-MISMATCH",
            "lines": [
                {
                    "grn_line": str(grn_line.id),
                    "quantity_returned": "2.000",
                    "asset_ids": [str(assets[1].id)],
                }
            ],
        },
        format="json",
    )
    assert quantity_mismatch.status_code == 400
    assert not SupplierReturn.objects.filter(reference="RET-ASSET-MISMATCH").exists()

    second = api_client.post(
        f"/api/v1/procurement/grns/{grn.id}/return/",
        {
            "reference": "RET-ASSET-TWO",
            "lines": [
                {
                    "grn_line": str(grn_line.id),
                    "quantity_returned": "1.000",
                    "asset_ids": [str(assets[1].id)],
                }
            ],
        },
        format="json",
    )
    assert second.status_code == 201
    assets[1].refresh_from_db()
    assert assets[1].status == Asset.Status.RETURNED_TO_SUPPLIER

    api_client.force_authenticate(base["parent"])
    parent_denied = api_client.post(
        f"/api/v1/procurement/grns/{grn.id}/return/",
        {
            "reference": "RET-PARENT",
            "lines": [
                {
                    "grn_line": str(grn_line.id),
                    "quantity_returned": "1.000",
                    "asset_ids": [str(assets[1].id)],
                }
            ],
        },
        format="json",
    )
    assert parent_denied.status_code in {403, 404}


@pytest.mark.django_db
def test_supplier_return_requires_assets_in_store(api_client, base):
    supplier = make_supplier(base, "SUP-ASSET-NOT-STORE")
    store = make_store(base, "ASSET-NOT-STORE")
    item = make_item(base, "ASSET-NOT-STORE-ITEM", InventoryItem.ItemType.ASSET_CONTROLLED)
    order, line = make_order(base, supplier, "PO-ASSET-NOT-STORE", "1.000", "900.00", item)
    api_client.force_authenticate(base["admin"])
    received = api_client.post(
        f"/api/v1/procurement/purchase-orders/{order.id}/receive/",
        receipt_payload(store, line, "1.000", "GRN-ASSET-NOT-STORE"),
        format="json",
    )
    assert received.status_code == 201
    grn = GoodsReceivedNote.objects.get(reference="GRN-ASSET-NOT-STORE")
    grn_line = GoodsReceivedNoteLine.objects.get(grn=grn)
    asset = Asset.objects.get(procurement_grn_line=grn_line)
    asset.status = Asset.Status.IN_USE
    asset.save(update_fields=["status", "updated_at"])

    denied = api_client.post(
        f"/api/v1/procurement/grns/{grn.id}/return/",
        {
            "reference": "RET-ASSET-NOT-STORE",
            "lines": [
                {
                    "grn_line": str(grn_line.id),
                    "quantity_returned": "1.000",
                    "asset_ids": [str(asset.id)],
                }
            ],
        },
        format="json",
    )
    assert denied.status_code == 400
    assert not SupplierReturn.objects.filter(reference="RET-ASSET-NOT-STORE").exists()
