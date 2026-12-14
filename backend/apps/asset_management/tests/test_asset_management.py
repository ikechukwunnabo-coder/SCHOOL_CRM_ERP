from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounting.models import JournalEntry, JournalLine, LedgerAccount
from apps.asset_management.models import (
    Asset,
    AssetAccountingPolicy,
    AssetAssignment,
    AssetCategory,
    AssetDepreciation,
    AssetDisposalRequest,
    AssetMaintenanceSchedule,
)
from apps.asset_management.policy import (
    approve_asset_accounting_policy,
    resolve_asset_accounting_policy,
)
from apps.institutions.models import Campus, Institution
from apps.inventory.models import InventoryItem, Store
from apps.permissions.models import Role, UserRole
from apps.permissions.roles import INSTITUTION_ADMIN, PARENT_GUARDIAN, PRINCIPAL
from apps.procurement.models import (
    GoodsReceivedNoteLine,
    PurchaseOrder,
    PurchaseOrderLine,
    Supplier,
)


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def base(db):
    inst = Institution.objects.create(code="ASSET", name="Asset Inst")
    campus = Campus.objects.create(institution=inst, code="MAIN", name="Main")
    User = get_user_model()
    admin = User.objects.create_user(
        email="asset-admin@test.com", password="pass12345", institution=inst, campus=campus
    )
    parent = User.objects.create_user(
        email="asset-parent@test.com", password="pass12345", institution=inst, campus=campus
    )
    for role_name in (INSTITUTION_ADMIN, PARENT_GUARDIAN):
        Role.objects.get_or_create(name=role_name, defaults={"is_system": True})
    UserRole.objects.create(user=admin, role=Role.objects.get(name=INSTITUTION_ADMIN))
    UserRole.objects.create(user=parent, role=Role.objects.get(name=PARENT_GUARDIAN))
    category = AssetCategory.objects.create(
        institution=inst, code="IT", name="IT Equipment", created_by=admin, updated_by=admin
    )
    return {
        "inst": inst,
        "campus": campus,
        "admin": admin,
        "parent": parent,
        "category": category,
    }


def make_asset(base, tag, status=Asset.Status.IN_STORE):
    return Asset.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        category=base["category"],
        asset_tag=tag,
        name=f"Asset {tag}",
        status=status,
        created_by=base["admin"],
        updated_by=base["admin"],
    )


def make_depreciable_asset(base, tag, cost="1200.00", residual="0", life=12):
    return Asset.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        category=base["category"],
        asset_tag=tag,
        name=f"Asset {tag}",
        status=Asset.Status.IN_USE,
        purchase_date=date(2026, 1, 1),
        purchase_cost=Decimal(cost),
        depreciation_method=Asset.DepreciationMethod.STRAIGHT_LINE,
        useful_life_months=life,
        residual_value=Decimal(residual),
        created_by=base["admin"],
        updated_by=base["admin"],
    )


def make_asset_item(base):
    return InventoryItem.objects.create(
        institution=base["inst"],
        sku="ASSET-ITEM",
        name="Managed Laptop",
        unit_of_measure="each",
        item_type=InventoryItem.ItemType.ASSET_CONTROLLED,
    )


def make_ledger_accounts(base):
    return {
        "expense": LedgerAccount.objects.create(
            institution=base["inst"], code="DEP-EXP", name="Depreciation Expense",
            account_type="expense",
        ),
        "accumulated": LedgerAccount.objects.create(
            institution=base["inst"], code="ACC-DEP", name="Accumulated Depreciation",
            account_type="asset",
        ),
        "asset_cost": LedgerAccount.objects.create(
            institution=base["inst"], code="ASSET-COST", name="Fixed Assets",
            account_type="asset",
        ),
        "loss": LedgerAccount.objects.create(
            institution=base["inst"], code="DISPOSAL-LOSS", name="Disposal Loss",
            account_type="expense",
        ),
        "proceeds": LedgerAccount.objects.create(
            institution=base["inst"], code="DISPOSAL-PROCEEDS", name="Disposal Proceeds",
            account_type="asset",
        ),
        "gain": LedgerAccount.objects.create(
            institution=base["inst"], code="DISPOSAL-GAIN", name="Gain on Disposal",
            account_type="income",
        ),
    }


@pytest.mark.django_db
def test_manual_asset_creation_generates_tag(api_client, base):
    api_client.force_authenticate(base["admin"])
    response = api_client.post(
        "/api/v1/assets/assets/",
        {"category": str(base["category"].id), "name": "Projector"},
        format="json",
    )
    assert response.status_code == 201
    asset = Asset.objects.get(name="Projector")
    assert asset.asset_tag.startswith("AST-ASSET-")
    assert asset.status == Asset.Status.IN_STORE


@pytest.mark.django_db
def test_grn_asset_line_creates_asset_record(api_client, base):
    supplier = Supplier.objects.create(
        institution=base["inst"], code="ASSET-SUP", name="Asset Supplier"
    )
    store = Store.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        code="ASSET-STORE",
        name="Asset Store",
    )
    item = make_asset_item(base)
    order = PurchaseOrder.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        supplier=supplier,
        reference="ASSET-PO",
        status=PurchaseOrder.Status.APPROVED,
    )
    order_line = PurchaseOrderLine.objects.create(
        institution=base["inst"],
        order=order,
        item=item,
        quantity=1,
        unit_cost=1500,
    )
    api_client.force_authenticate(base["admin"])
    response = api_client.post(
        f"/api/v1/procurement/purchase-orders/{order.id}/receive/",
        {
            "store": str(store.id),
            "reference": "ASSET-GRN",
            "lines": [
                {"order_line": str(order_line.id), "quantity_received": "1.000"}
            ],
        },
        format="json",
    )
    assert response.status_code == 201
    grn_line = GoodsReceivedNoteLine.objects.get(grn__reference="ASSET-GRN")
    asset = Asset.objects.get(procurement_grn_line=grn_line)
    assert asset.name == "Managed Laptop"
    assert asset.purchase_cost == 1500
    assert asset.store_id == store.id
    assert grn_line.asset_routing_completed is True


@pytest.mark.django_db
def test_asset_assign_and_return_lifecycle(api_client, base):
    asset = make_asset(base, "AST-ASSET-000100")
    api_client.force_authenticate(base["admin"])

    assigned = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/assign/",
        {"assigned_to": str(base["admin"].id), "notes": "Issued to admin"},
        format="json",
    )
    assert assigned.status_code == 201
    asset.refresh_from_db()
    assert asset.status == Asset.Status.IN_USE
    assert asset.assigned_to_id == base["admin"].id
    assignment = AssetAssignment.objects.get(asset=asset)
    assert assignment.status == AssetAssignment.Status.ACTIVE

    returned = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/return_to_store/",
        {"notes": "Returned after use"},
        format="json",
    )
    assert returned.status_code == 200
    asset.refresh_from_db()
    assignment.refresh_from_db()
    assert asset.status == Asset.Status.IN_STORE
    assert asset.assigned_to_id is None
    assert assignment.status == AssetAssignment.Status.RETURNED
    assert assignment.returned_at is not None


@pytest.mark.django_db
def test_asset_dispose_requires_reason_and_is_recorded(api_client, base):
    asset = make_asset(base, "AST-ASSET-000101")
    api_client.force_authenticate(base["admin"])

    missing_reason = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/dispose/", {}, format="json"
    )
    assert missing_reason.status_code == 400

    response = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/dispose/",
        {"reason": "Damaged beyond repair"},
        format="json",
    )
    assert response.status_code == 200
    asset.refresh_from_db()
    assert asset.status == Asset.Status.DISPOSED
    assert asset.disposal_reason == "Damaged beyond repair"
    assert asset.disposal_date is not None


@pytest.mark.django_db
def test_parent_cannot_assign_asset(api_client, base):
    asset = make_asset(base, "AST-ASSET-000102")
    api_client.force_authenticate(base["parent"])
    response = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/assign/",
        {"assigned_to": str(base["parent"].id)},
        format="json",
    )
    assert response.status_code in {403, 404}
    assert AssetAssignment.objects.filter(asset=asset).count() == 0


@pytest.mark.django_db
def test_straight_line_depreciation_posts_entries_and_current_book_value(api_client, base):
    asset = make_depreciable_asset(base, "AST-ASSET-DEP-001")
    api_client.force_authenticate(base["admin"])

    posted = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/depreciate/",
        {"period": "2026-11-30", "notes": "Monthly entry"},
        format="json",
    )
    assert posted.status_code == 201
    assert Decimal(posted.data["amount"]) == Decimal("100.00")
    assert Decimal(posted.data["accumulated_depreciation"]) == Decimal("100.00")
    assert Decimal(posted.data["book_value"]) == Decimal("1100.00")
    asset.refresh_from_db()
    assert asset.accumulated_depreciation == Decimal("100.00")
    assert asset.depreciation_posted_through == date(2026, 11, 30)
    detail = api_client.get(f"/api/v1/assets/assets/{asset.id}/")
    assert Decimal(detail.data["current_book_value"]) == Decimal("1100.00")

    duplicate = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/depreciate/",
        {"period": "2026-11-30"},
        format="json",
    )
    assert duplicate.status_code == 400
    assert AssetDepreciation.objects.filter(asset=asset).count() == 1

    api_client.force_authenticate(base["parent"])
    denied = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/depreciate/",
        {"period": "2026-12-31"},
        format="json",
    )
    assert denied.status_code in {403, 404}


@pytest.mark.django_db
def test_depreciation_stops_at_residual_value(api_client, base):
    asset = make_depreciable_asset(
        base, "AST-ASSET-DEP-002", cost="100.00", residual="20.00", life=1
    )
    api_client.force_authenticate(base["admin"])

    first = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/depreciate/",
        {"period": "2026-11-30"},
        format="json",
    )
    assert first.status_code == 201
    assert Decimal(first.data["amount"]) == Decimal("80.00")
    assert Decimal(first.data["book_value"]) == Decimal("20.00")

    second = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/depreciate/",
        {"period": "2026-12-31"},
        format="json",
    )
    assert second.status_code == 400
    assert AssetDepreciation.objects.filter(asset=asset).count() == 1


@pytest.mark.django_db
def test_maintenance_schedule_completion_creates_follow_up(api_client, base):
    asset = make_asset(base, "AST-ASSET-MAINT-001")
    api_client.force_authenticate(base["admin"])

    created = api_client.post(
        "/api/v1/assets/asset-maintenance/",
        {
            "asset": str(asset.id),
            "title": "Inspect projector lamp",
            "scheduled_date": "2026-12-01",
            "frequency_days": 30,
            "vendor": "Campus Tech",
        },
        format="json",
    )
    assert created.status_code == 201
    schedule = AssetMaintenanceSchedule.objects.get(pk=created.data["id"])

    completed = api_client.post(
        f"/api/v1/assets/asset-maintenance/{schedule.id}/complete/",
        {"notes": "Lamp inspected", "create_next": True, "next_date": "2026-12-31"},
        format="json",
    )
    assert completed.status_code == 200
    schedule.refresh_from_db()
    assert schedule.status == AssetMaintenanceSchedule.Status.COMPLETED
    assert schedule.completed_at is not None
    assert schedule.notes == "Lamp inspected"
    next_schedule = AssetMaintenanceSchedule.objects.get(
        asset=asset, status=AssetMaintenanceSchedule.Status.SCHEDULED
    )
    assert str(next_schedule.scheduled_date) == "2026-12-31"
    assert next_schedule.title == schedule.title


@pytest.mark.django_db
def test_barcode_label_available_to_admin_and_denied_to_parent(api_client, base):
    asset = make_asset(base, "AST-ASSET-BAR-001")
    api_client.force_authenticate(base["admin"])

    response = api_client.get(f"/api/v1/assets/assets/{asset.id}/barcode/")
    assert response.status_code == 200
    assert response.data["asset_tag"] == asset.asset_tag
    assert response.data["barcode"] == asset.asset_tag
    assert "<svg" in response.data["barcode_svg"]
    assert asset.asset_tag in response.data["barcode_svg"]
    assert response.data["barcode_svg"].count("<rect") > 2

    api_client.force_authenticate(base["parent"])
    denied = api_client.get(f"/api/v1/assets/assets/{asset.id}/barcode/")
    assert denied.status_code in {403, 404}


@pytest.mark.django_db
@override_settings(
    ASSET_GL_POSTING_ENABLED=True,
    ASSET_GL_DEPRECIATION_EXPENSE_ACCOUNT="DEP-EXP",
    ASSET_GL_ACCUMULATED_DEPRECIATION_ACCOUNT="ACC-DEP",
)
def test_depreciation_posts_balanced_gl_entry_once(api_client, base):
    make_ledger_accounts(base)
    asset = make_depreciable_asset(base, "AST-ASSET-GL-DEP-001")
    api_client.force_authenticate(base["admin"])

    posted = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/depreciate/",
        {"period": "2026-11-30"},
        format="json",
    )
    assert posted.status_code == 201
    entry = AssetDepreciation.objects.get(asset=asset)
    journal = entry.journal_entry
    assert journal is not None
    assert journal.status == JournalEntry.Status.POSTED
    assert journal.source_type == "asset_management.AssetDepreciation"
    assert journal.source_id == str(entry.id)
    lines = JournalLine.objects.filter(entry=journal)
    assert lines.count() == 2
    assert sum((line.debit for line in lines), Decimal("0.00")) == entry.amount
    assert sum((line.credit for line in lines), Decimal("0.00")) == entry.amount

    duplicate = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/depreciate/",
        {"period": "2026-11-30"},
        format="json",
    )
    assert duplicate.status_code == 400
    assert JournalEntry.objects.count() == 1


@pytest.mark.django_db
@override_settings(
    ASSET_GL_POSTING_ENABLED=True,
    ASSET_GL_ACCUMULATED_DEPRECIATION_ACCOUNT="ACC-DEP",
    ASSET_GL_ASSET_COST_ACCOUNT="ASSET-COST",
    ASSET_GL_DISPOSAL_LOSS_ACCOUNT="DISPOSAL-LOSS",
)
def test_disposal_approval_posts_gl_entry_and_disposes_asset(api_client, base):
    accounts = make_ledger_accounts(base)
    asset = make_depreciable_asset(
        base, "AST-ASSET-GL-DIS-001", cost="500.00", life=5
    )
    asset.accumulated_depreciation = Decimal("100.00")
    asset.save(update_fields=["accumulated_depreciation"])
    api_client.force_authenticate(base["admin"])

    requested = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/request-disposal/",
        {"reason": "Obsolete equipment"},
        format="json",
    )
    assert requested.status_code == 201
    disposal_request = AssetDisposalRequest.objects.get(pk=requested.data["id"])
    assert disposal_request.status == AssetDisposalRequest.Status.PENDING

    approved = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/approve-disposal/", {}, format="json"
    )
    assert approved.status_code == 200
    disposal_request.refresh_from_db()
    asset.refresh_from_db()
    assert disposal_request.status == AssetDisposalRequest.Status.DISPOSED
    assert disposal_request.approved_by_id == base["admin"].id
    assert asset.status == Asset.Status.DISPOSED
    assert disposal_request.journal_entry is not None

    journal = disposal_request.journal_entry
    assert journal.status == JournalEntry.Status.POSTED
    assert journal.source_type == "asset_management.AssetDisposalRequest"
    lines = {line.account_id: line for line in JournalLine.objects.filter(entry=journal)}
    assert lines[accounts["accumulated"].id].debit == Decimal("100.00")
    assert lines[accounts["loss"].id].debit == Decimal("400.00")
    assert lines[accounts["asset_cost"].id].credit == Decimal("500.00")


@pytest.mark.django_db
def test_disposal_request_can_be_rejected_without_disposing_asset(api_client, base):
    asset = make_asset(base, "AST-ASSET-DIS-REJ-001")
    api_client.force_authenticate(base["admin"])

    requested = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/request-disposal/",
        {"reason": "Replacement available"},
        format="json",
    )
    assert requested.status_code == 201
    disposal_request = AssetDisposalRequest.objects.get(pk=requested.data["id"])

    rejected = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/reject-disposal/",
        {"reason": "Asset is still needed"},
        format="json",
    )
    assert rejected.status_code == 200
    disposal_request.refresh_from_db()
    asset.refresh_from_db()
    assert disposal_request.status == AssetDisposalRequest.Status.REJECTED
    assert disposal_request.rejection_reason == "Asset is still needed"
    assert asset.status == Asset.Status.IN_STORE


@pytest.mark.django_db
def test_parent_cannot_approve_disposal_request(api_client, base):
    asset = make_asset(base, "AST-ASSET-DIS-DENY-001")
    api_client.force_authenticate(base["admin"])
    requested = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/request-disposal/",
        {"reason": "End of life"},
        format="json",
    )
    assert requested.status_code == 201

    api_client.force_authenticate(base["parent"])
    denied = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/approve-disposal/", {}, format="json"
    )
    assert denied.status_code in {403, 404}
    disposal_request = AssetDisposalRequest.objects.get(pk=requested.data["id"])
    assert disposal_request.status == AssetDisposalRequest.Status.PENDING
    asset.refresh_from_db()
    assert asset.status == Asset.Status.IN_STORE


@pytest.mark.django_db
def test_policy_defaults_apply_to_new_assets(api_client, base):
    AssetAccountingPolicy.objects.create(
        institution=base["inst"],
        code="POLICY-DEFAULT",
        name="Default policy",
        effective_from=date(2026, 1, 1),
        status=AssetAccountingPolicy.Status.APPROVED,
        approved_by=base["admin"],
        approved_at=timezone.now(),
        depreciation_method=Asset.DepreciationMethod.STRAIGHT_LINE,
        useful_life_months=24,
        residual_value=Decimal("100.00"),
        created_by=base["admin"],
        updated_by=base["admin"],
    )
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        "/api/v1/assets/assets/",
        {"category": str(base["category"].id), "name": "Policy laptop"},
        format="json",
    )
    assert response.status_code == 201
    asset = Asset.objects.get(name="Policy laptop")
    assert asset.depreciation_method == Asset.DepreciationMethod.STRAIGHT_LINE
    assert asset.useful_life_months == 24
    assert asset.residual_value == Decimal("100.00")


@pytest.mark.django_db
@override_settings(
    ASSET_GL_POSTING_ENABLED=True,
    ASSET_GL_DEPRECIATION_EXPENSE_ACCOUNT="MISSING-EXPENSE",
    ASSET_GL_ACCUMULATED_DEPRECIATION_ACCOUNT="MISSING-ACCUMULATED",
)
def test_policy_accounts_drive_gl_posting(api_client, base):
    accounts = make_ledger_accounts(base)
    AssetAccountingPolicy.objects.create(
        institution=base["inst"],
        code="POLICY-GL",
        name="GL policy",
        effective_from=date(2026, 1, 1),
        status=AssetAccountingPolicy.Status.APPROVED,
        approved_by=base["admin"],
        approved_at=timezone.now(),
        depreciation_method=Asset.DepreciationMethod.STRAIGHT_LINE,
        useful_life_months=12,
        depreciation_expense_account=accounts["expense"],
        accumulated_depreciation_account=accounts["accumulated"],
        asset_cost_account=accounts["asset_cost"],
        disposal_loss_account=accounts["loss"],
        created_by=base["admin"],
        updated_by=base["admin"],
    )
    asset = make_depreciable_asset(base, "AST-ASSET-POLICY-GL-001")
    api_client.force_authenticate(base["admin"])

    posted = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/depreciate/",
        {"period": "2026-11-30"},
        format="json",
    )
    assert posted.status_code == 201
    entry = AssetDepreciation.objects.get(asset=asset)
    assert entry.journal_entry is not None
    account_ids = {
        line.account_id for line in JournalLine.objects.filter(entry=entry.journal_entry)
    }
    assert account_ids == {accounts["expense"].id, accounts["accumulated"].id}


@pytest.mark.django_db
def test_policy_resolve_and_bootstrap_actions(api_client, base):
    api_client.force_authenticate(base["admin"])

    fallback = api_client.get("/api/v1/assets/asset-accounting-policies/resolve/")
    assert fallback.status_code == 200
    assert fallback.data["source"] == "settings"

    bootstrapped = api_client.post(
        "/api/v1/assets/asset-accounting-policies/bootstrap/",
        {"as_of": "2026-11-30"},
        format="json",
    )
    assert bootstrapped.status_code == 201
    assert AssetAccountingPolicy.objects.count() == 1

    resolved = api_client.get("/api/v1/assets/asset-accounting-policies/resolve/")
    assert resolved.status_code == 200
    assert resolved.data["source"] == "database"
    assert resolved.data["code"] == "DEFAULT-MAIN"


@pytest.mark.django_db
def test_parent_cannot_configure_asset_accounting_policy(api_client, base):
    api_client.force_authenticate(base["parent"])
    response = api_client.get("/api/v1/assets/asset-accounting-policies/resolve/")
    assert response.status_code in {403, 404}
    assert AssetAccountingPolicy.objects.count() == 0


@pytest.mark.django_db
def test_campus_policy_takes_precedence_over_institution_policy(api_client, base):
    AssetAccountingPolicy.objects.create(
        institution=base["inst"],
        code="POLICY-INST",
        name="Institution policy",
        effective_from=date(2026, 1, 1),
        status=AssetAccountingPolicy.Status.APPROVED,
        approved_by=base["admin"],
        approved_at=timezone.now(),
        useful_life_months=12,
    )
    AssetAccountingPolicy.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        code="POLICY-CAMPUS",
        name="Campus policy",
        effective_from=date(2026, 1, 1),
        status=AssetAccountingPolicy.Status.APPROVED,
        approved_by=base["admin"],
        approved_at=timezone.now(),
        useful_life_months=24,
    )

    campus_policy = resolve_asset_accounting_policy(
        institution=base["inst"], campus=base["campus"], as_of=date(2026, 11, 30)
    )
    institution_policy = resolve_asset_accounting_policy(
        institution=base["inst"], campus=None, as_of=date(2026, 11, 30)
    )
    assert campus_policy.code == "POLICY-CAMPUS"
    assert campus_policy.useful_life_months == 24
    assert institution_policy.code == "POLICY-INST"
    assert institution_policy.useful_life_months == 12


@pytest.mark.django_db
def test_ledger_account_referenced_by_active_policy_is_governed(api_client, base):
    accounts = make_ledger_accounts(base)
    account = accounts["expense"]
    AssetAccountingPolicy.objects.create(
        institution=base["inst"],
        code="POLICY-GOVERNANCE",
        name="Governance policy",
        effective_from=date(2026, 1, 1),
        status=AssetAccountingPolicy.Status.APPROVED,
        approved_by=base["admin"],
        approved_at=timezone.now(),
        depreciation_expense_account=account,
        created_by=base["admin"],
        updated_by=base["admin"],
    )
    api_client.force_authenticate(base["admin"])

    deactivate = api_client.patch(
        f"/api/v1/accounting/accounts/{account.id}/",
        {"is_active": False},
        format="json",
    )
    assert deactivate.status_code == 409
    account.refresh_from_db()
    assert account.is_active is True

    delete = api_client.delete(f"/api/v1/accounting/accounts/{account.id}/")
    assert delete.status_code == 409
    assert LedgerAccount.objects.filter(pk=account.pk).exists()


@pytest.mark.django_db
@override_settings(
    ASSET_GL_POSTING_ENABLED=True,
    ASSET_GL_ACCUMULATED_DEPRECIATION_ACCOUNT="ACC-DEP",
    ASSET_GL_ASSET_COST_ACCOUNT="ASSET-COST",
    ASSET_GL_DISPOSAL_LOSS_ACCOUNT="DISPOSAL-LOSS",
    ASSET_GL_DISPOSAL_PROCEEDS_ACCOUNT="DISPOSAL-PROCEEDS",
    ASSET_GL_DISPOSAL_GAIN_ACCOUNT="DISPOSAL-GAIN",
)
def test_disposal_proceeds_offset_recorded_loss(api_client, base):
    accounts = make_ledger_accounts(base)
    asset = make_depreciable_asset(
        base, "AST-ASSET-PROCEEDS-001", cost="500.00", life=5
    )
    asset.accumulated_depreciation = Decimal("100.00")
    asset.save(update_fields=["accumulated_depreciation"])
    api_client.force_authenticate(base["admin"])

    requested = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/request-disposal/",
        {"reason": "Obsolete equipment"},
        format="json",
    )
    assert requested.status_code == 201
    approved = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/approve-disposal/", {}, format="json"
    )
    assert approved.status_code == 200

    recorded = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/record-proceeds/",
        {"proceeds_amount": "150.00"},
        format="json",
    )
    assert recorded.status_code == 200
    disposal_request = AssetDisposalRequest.objects.get(pk=requested.data["id"])
    assert disposal_request.proceeds_amount == Decimal("150.00")
    assert disposal_request.proceeds_recorded_by_id == base["admin"].id
    assert disposal_request.proceeds_recorded_at is not None
    assert disposal_request.proceeds_journal_entry is not None
    assert disposal_request.proceeds_journal_entry_id != disposal_request.journal_entry_id

    entry = disposal_request.proceeds_journal_entry
    assert entry.status == JournalEntry.Status.POSTED
    lines = {line.account_id: line for line in JournalLine.objects.filter(entry=entry)}
    assert lines[accounts["proceeds"].id].debit == Decimal("150.00")
    assert lines[accounts["loss"].id].credit == Decimal("150.00")
    assert accounts["gain"].id not in lines
    assert JournalEntry.objects.count() == 2


@pytest.mark.django_db
@override_settings(
    ASSET_GL_POSTING_ENABLED=True,
    ASSET_GL_ACCUMULATED_DEPRECIATION_ACCOUNT="ACC-DEP",
    ASSET_GL_ASSET_COST_ACCOUNT="ASSET-COST",
    ASSET_GL_DISPOSAL_LOSS_ACCOUNT="DISPOSAL-LOSS",
    ASSET_GL_DISPOSAL_PROCEEDS_ACCOUNT="DISPOSAL-PROCEEDS",
    ASSET_GL_DISPOSAL_GAIN_ACCOUNT="DISPOSAL-GAIN",
)
def test_disposal_proceeds_above_book_value_records_gain(api_client, base):
    accounts = make_ledger_accounts(base)
    asset = make_depreciable_asset(
        base, "AST-ASSET-PROCEEDS-002", cost="500.00", life=5
    )
    asset.accumulated_depreciation = Decimal("100.00")
    asset.save(update_fields=["accumulated_depreciation"])
    api_client.force_authenticate(base["admin"])

    requested = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/request-disposal/",
        {"reason": "Replacement purchased"},
        format="json",
    )
    assert requested.status_code == 201
    approved = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/approve-disposal/", {}, format="json"
    )
    assert approved.status_code == 200

    recorded = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/record-proceeds/",
        {"proceeds_amount": "550.00"},
        format="json",
    )
    assert recorded.status_code == 200
    disposal_request = AssetDisposalRequest.objects.get(pk=requested.data["id"])
    entry = disposal_request.proceeds_journal_entry
    lines = {line.account_id: line for line in JournalLine.objects.filter(entry=entry)}
    assert lines[accounts["proceeds"].id].debit == Decimal("550.00")
    assert lines[accounts["loss"].id].credit == Decimal("400.00")
    assert lines[accounts["gain"].id].credit == Decimal("150.00")


@pytest.mark.django_db
@override_settings(
    ASSET_GL_POSTING_ENABLED=True,
    ASSET_GL_ACCUMULATED_DEPRECIATION_ACCOUNT="ACC-DEP",
    ASSET_GL_ASSET_COST_ACCOUNT="ASSET-COST",
    ASSET_GL_DISPOSAL_LOSS_ACCOUNT="DISPOSAL-LOSS",
    ASSET_GL_DISPOSAL_PROCEEDS_ACCOUNT="DISPOSAL-PROCEEDS",
    ASSET_GL_DISPOSAL_GAIN_ACCOUNT="DISPOSAL-GAIN",
)
def test_disposal_proceeds_recording_is_idempotent_and_scoped(api_client, base):
    make_ledger_accounts(base)
    asset = make_asset(base, "AST-ASSET-PROCEEDS-003")
    asset.purchase_cost = Decimal("200.00")
    asset.save(update_fields=["purchase_cost"])
    api_client.force_authenticate(base["admin"])

    requested = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/request-disposal/",
        {"reason": "Damaged beyond repair"},
        format="json",
    )
    assert requested.status_code == 201
    approved = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/approve-disposal/", {}, format="json"
    )
    assert approved.status_code == 200

    recorded = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/record-proceeds/",
        {"proceeds_amount": "50.00"},
        format="json",
    )
    assert recorded.status_code == 200
    assert JournalEntry.objects.count() == 2

    repeated = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/record-proceeds/",
        {"proceeds_amount": "50.00"},
        format="json",
    )
    assert repeated.status_code == 200
    assert JournalEntry.objects.count() == 2

    conflicting = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/record-proceeds/",
        {"proceeds_amount": "75.00"},
        format="json",
    )
    assert conflicting.status_code == 400

    api_client.force_authenticate(base["parent"])
    denied = api_client.post(
        f"/api/v1/assets/assets/{asset.id}/record-proceeds/",
        {"proceeds_amount": "50.00"},
        format="json",
    )
    assert denied.status_code in {403, 404}

@pytest.mark.django_db
def test_policy_api_requires_approval_before_resolution(api_client, base):
    Role.objects.get_or_create(name=PRINCIPAL, defaults={"is_system": True})
    approver = get_user_model().objects.create_user(
        email="asset-principal@test.com",
        password="pass12345",
        institution=base["inst"],
        campus=base["campus"],
    )
    UserRole.objects.create(user=approver, role=Role.objects.get(name=PRINCIPAL))

    api_client.force_authenticate(base["admin"])
    created = api_client.post(
        "/api/v1/assets/asset-accounting-policies/",
        {
            "code": "GOV-API",
            "name": "Governed policy",
            "effective_from": "2026-01-01",
            "useful_life_months": 24,
        },
        format="json",
    )
    assert created.status_code == 201
    assert created.data["status"] == AssetAccountingPolicy.Status.DRAFT
    assert created.data["is_active"] is False

    unresolved = api_client.get("/api/v1/assets/asset-accounting-policies/resolve/")
    assert unresolved.status_code == 200
    assert unresolved.data["source"] == "settings"

    api_client.force_authenticate(approver)
    approved = api_client.post(
        f"/api/v1/assets/asset-accounting-policies/{created.data['id']}/approve/",
        {},
        format="json",
    )
    assert approved.status_code == 200
    assert approved.data["status"] == AssetAccountingPolicy.Status.APPROVED
    assert approved.data["is_active"] is True
    assert approved.data["approved_by"] == approver.id
    assert approved.data["approved_at"] is not None

    api_client.force_authenticate(base["admin"])
    resolved = api_client.get("/api/v1/assets/asset-accounting-policies/resolve/")
    assert resolved.status_code == 200
    assert resolved.data["source"] == "database"
    assert resolved.data["code"] == "GOV-API"


@pytest.mark.django_db
def test_policy_self_approval_and_approved_edits_are_denied(api_client, base):
    api_client.force_authenticate(base["admin"])
    created = api_client.post(
        "/api/v1/assets/asset-accounting-policies/",
        {
            "code": "GOV-SELF",
            "name": "Self approval policy",
            "effective_from": "2026-01-01",
        },
        format="json",
    )
    assert created.status_code == 201

    self_approval = api_client.post(
        f"/api/v1/assets/asset-accounting-policies/{created.data['id']}/approve/",
        {},
        format="json",
    )
    assert self_approval.status_code == 409

    policy = AssetAccountingPolicy.objects.get(pk=created.data["id"])
    approve_asset_accounting_policy(policy=policy, actor=None)
    edited = api_client.patch(
        f"/api/v1/assets/asset-accounting-policies/{policy.id}/",
        {"name": "Changed after approval"},
        format="json",
    )
    assert edited.status_code == 409


@pytest.mark.django_db
def test_overlapping_approved_policy_window_is_denied(api_client, base):
    Role.objects.get_or_create(name=PRINCIPAL, defaults={"is_system": True})
    approver = get_user_model().objects.create_user(
        email="asset-overlap-principal@test.com",
        password="pass12345",
        institution=base["inst"],
        campus=base["campus"],
    )
    UserRole.objects.create(user=approver, role=Role.objects.get(name=PRINCIPAL))
    AssetAccountingPolicy.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        code="GOV-FIRST",
        name="First policy",
        effective_from=date(2026, 1, 1),
        effective_to=date(2026, 6, 30),
        status=AssetAccountingPolicy.Status.APPROVED,
        approved_by=base["admin"],
        approved_at=timezone.now(),
        created_by=base["admin"],
        updated_by=base["admin"],
    )

    api_client.force_authenticate(base["admin"])
    created = api_client.post(
        "/api/v1/assets/asset-accounting-policies/",
        {
            "code": "GOV-OVERLAP",
            "name": "Overlapping policy",
            "effective_from": "2026-05-01",
            "effective_to": "2026-12-31",
        },
        format="json",
    )
    assert created.status_code == 201

    api_client.force_authenticate(approver)
    denied = api_client.post(
        f"/api/v1/assets/asset-accounting-policies/{created.data['id']}/approve/",
        {},
        format="json",
    )
    assert denied.status_code == 409


@pytest.mark.django_db
def test_policy_retirement_excludes_it_from_resolution(api_client, base):
    policy = AssetAccountingPolicy.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        code="GOV-RETIRE",
        name="Retired policy",
        effective_from=date(2026, 1, 1),
        useful_life_months=24,
        status=AssetAccountingPolicy.Status.APPROVED,
        approved_by=base["admin"],
        approved_at=timezone.now(),
        created_by=base["admin"],
        updated_by=base["admin"],
    )
    api_client.force_authenticate(base["admin"])
    resolved_before = api_client.get("/api/v1/assets/asset-accounting-policies/resolve/")
    assert resolved_before.data["source"] == "database"

    retired = api_client.post(
        f"/api/v1/assets/asset-accounting-policies/{policy.id}/retire/",
        {},
        format="json",
    )
    assert retired.status_code == 200
    assert retired.data["status"] == AssetAccountingPolicy.Status.RETIRED
    assert retired.data["is_active"] is False

    resolved_after = api_client.get("/api/v1/assets/asset-accounting-policies/resolve/")
    assert resolved_after.data["source"] == "settings"


@pytest.mark.django_db
def test_policy_account_references_are_institution_scoped(api_client, base):
    other_institution = Institution.objects.create(code="OTHERPOL", name="Other Policy Inst")
    foreign_account = LedgerAccount.objects.create(
        institution=other_institution,
        code="FOREIGN",
        name="Foreign account",
        account_type="expense",
    )
    api_client.force_authenticate(base["admin"])
    response = api_client.post(
        "/api/v1/assets/asset-accounting-policies/",
        {
            "code": "GOV-ACCOUNT-SCOPE",
            "name": "Account scope policy",
            "effective_from": "2026-01-01",
            "disposal_proceeds_account": str(foreign_account.id),
            "disposal_gain_account": str(foreign_account.id),
        },
        format="json",
    )
    assert response.status_code == 400
