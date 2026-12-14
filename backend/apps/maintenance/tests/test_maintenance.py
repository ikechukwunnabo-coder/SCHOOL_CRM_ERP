import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal
from urllib.error import URLError

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounting.models import JournalEntry, LedgerAccount
from apps.asset_management.models import Asset, AssetCategory
from apps.employees.models import Employee
from apps.institutions.models import Campus, Institution
from apps.inventory.models import InventoryItem, StockBalance, StockMovement, Store
from apps.maintenance.gl_integration import post_work_order_to_gl
from apps.maintenance.models import (
    MaintenanceRequest,
    WorkOrder,
    WorkOrderDispatch,
    WorkOrderDispatchEvent,
    WorkOrderPartIssue,
    WorkOrderUpdate,
)
from apps.maintenance.tasks import send_sla_reminders as send_sla_reminders_task
from apps.notifications.models import Notification
from apps.permissions.models import Role, UserRole
from apps.permissions.roles import INSTITUTION_ADMIN, PARENT_GUARDIAN
from apps.transport.models import Vehicle


class FakeProviderResponse:
    def __init__(self, status=202):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


def provider_callback_signature(body):
    return hmac.new(
        b"maintenance-callback-secret",
        body.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def base(db):
    inst = Institution.objects.create(code="MNT", name="Maintenance Inst")
    campus = Campus.objects.create(institution=inst, code="MAIN", name="Main")
    User = get_user_model()
    admin = User.objects.create_user(
        email="mnt-admin@test.com", password="pass12345", institution=inst, campus=campus
    )
    parent = User.objects.create_user(
        email="mnt-parent@test.com", password="pass12345", institution=inst, campus=campus
    )
    technician_user = User.objects.create_user(
        email="mnt-tech@test.com", password="pass12345", institution=inst, campus=campus
    )
    for role_name in (INSTITUTION_ADMIN, PARENT_GUARDIAN):
        Role.objects.get_or_create(name=role_name, defaults={"is_system": True})
    UserRole.objects.create(user=admin, role=Role.objects.get(name=INSTITUTION_ADMIN))
    UserRole.objects.create(user=parent, role=Role.objects.get(name=PARENT_GUARDIAN))
    employee = Employee.objects.create(
        institution=inst,
        campus=campus,
        employee_number="EMP-MNT-001",
        first_name="Main",
        last_name="Tenance",
        user=technician_user,
        status=Employee.Status.ACTIVE,
    )
    category = AssetCategory.objects.create(
        institution=inst, code="MNT-CAT", name="Maintainable"
    )
    asset = Asset.objects.create(
        institution=inst,
        campus=campus,
        category=category,
        asset_tag="MNT-ASSET-001",
        name="Projector",
    )
    return {
        "inst": inst,
        "campus": campus,
        "admin": admin,
        "parent": parent,
        "technician": technician_user,
        "employee": employee,
        "asset": asset,
    }


def create_request(api_client, base, title="Leaking tap", asset=None, vehicle=None):
    payload = {
        "title": title,
        "description": "Please inspect and repair",
        "priority": "high",
        "location": "Block A",
    }
    if asset is not None:
        payload["asset"] = str(asset.id)
    if vehicle is not None:
        payload["vehicle"] = str(vehicle.id)
    return api_client.post(
        "/api/v1/maintenance/requests/", payload, format="json"
    )


@pytest.mark.django_db
def test_admin_can_create_request_work_order_and_history(api_client, base):
    api_client.force_authenticate(base["admin"])
    request_response = create_request(api_client, base, asset=base["asset"])
    assert request_response.status_code == 201
    assert request_response.data["source"] == "asset"
    request_id = request_response.data["id"]

    duplicate = api_client.post(
        f"/api/v1/maintenance/requests/{request_id}/create_work_order/",
        {"assigned_to": str(base["employee"].id), "notes": "Assign to technician"},
        format="json",
    )
    assert duplicate.status_code == 201
    work_order = WorkOrder.objects.get(request_id=request_id)
    assert work_order.status == WorkOrder.Status.ASSIGNED
    assert work_order.asset_id == base["asset"].id
    assert WorkOrderUpdate.objects.filter(work_order=work_order).exists()

    updates = api_client.get("/api/v1/maintenance/work-order-updates/")
    assert updates.status_code == 200
    denied_post = api_client.post(
        "/api/v1/maintenance/work-order-updates/",
        {"work_order": str(work_order.id), "to_status": "completed"},
        format="json",
    )
    assert denied_post.status_code == 405


@pytest.mark.django_db
def test_vehicle_maintenance_request_links_vehicle_to_work_order(api_client, base):
    vehicle = Vehicle.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        registration_number="MNT-BUS-001",
        make="Toyota",
        vehicle_model="Coaster",
        capacity=30,
    )
    api_client.force_authenticate(base["admin"])
    request_response = create_request(
        api_client, base, title="Bus brake inspection", vehicle=vehicle
    )
    assert request_response.status_code == 201
    assert request_response.data["source"] == "vehicle"
    request_id = request_response.data["id"]

    work_order_response = api_client.post(
        f"/api/v1/maintenance/requests/{request_id}/create_work_order/",
        {"notes": "Inspect before next trip"},
        format="json",
    )
    assert work_order_response.status_code == 201
    work_order = WorkOrder.objects.get(request_id=request_id)
    assert work_order.vehicle_id == vehicle.id
    assert work_order.asset_id is None
    assert str(work_order_response.data["vehicle"]) == str(vehicle.id)


@pytest.mark.django_db
def test_vehicle_maintenance_request_rejects_conflicting_and_cross_scope_links(
    api_client, base
):
    vehicle = Vehicle.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        registration_number="MNT-BUS-002",
        capacity=30,
    )
    other_inst = Institution.objects.create(code="MVT", name="Other Vehicle Inst")
    other_campus = Campus.objects.create(
        institution=other_inst, code="MAIN", name="Other Vehicle Main"
    )
    other_vehicle = Vehicle.objects.create(
        institution=other_inst,
        campus=other_campus,
        registration_number="MVT-BUS-001",
        capacity=20,
    )
    api_client.force_authenticate(base["admin"])

    conflicting = create_request(
        api_client, base, asset=base["asset"], vehicle=vehicle
    )
    assert conflicting.status_code == 400
    assert "vehicle" in conflicting.data["errors"]

    cross_scope = create_request(
        api_client, base, title="Cross-scope bus", vehicle=other_vehicle
    )
    assert cross_scope.status_code in {403, 404}
    assert not MaintenanceRequest.objects.filter(title="Cross-scope bus").exists()


@pytest.mark.django_db
def test_work_order_transition_sequence_is_enforced(api_client, base):
    api_client.force_authenticate(base["admin"])
    request_response = create_request(api_client, base, title="Broken AC")
    request_id = request_response.data["id"]

    work_order_response = api_client.post(
        f"/api/v1/maintenance/requests/{request_id}/create_work_order/",
        {"vendor": "Local Repair Co"},
        format="json",
    )
    assert work_order_response.status_code == 201
    work_order_id = work_order_response.data["id"]
    assert work_order_response.data["status"] == WorkOrder.Status.DRAFT

    duplicate = api_client.post(
        f"/api/v1/maintenance/requests/{request_id}/create_work_order/",
        {},
        format="json",
    )
    assert duplicate.status_code == 400

    early_start = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order_id}/start/",
        {},
        format="json",
    )
    assert early_start.status_code == 400

    assigned = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order_id}/assign/",
        {"assigned_to": str(base["employee"].id)},
        format="json",
    )
    assert assigned.status_code == 200
    assert assigned.data["status"] == WorkOrder.Status.ASSIGNED

    started = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order_id}/start/",
        {},
        format="json",
    )
    assert started.status_code == 200
    assert started.data["status"] == WorkOrder.Status.IN_PROGRESS

    completed = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order_id}/complete/",
        {"actual_cost": "125.50", "notes": "Replaced compressor"},
        format="json",
    )
    assert completed.status_code == 200
    assert completed.data["status"] == WorkOrder.Status.COMPLETED
    assert JournalEntry.objects.count() == 0

    repeat_complete = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order_id}/complete/",
        {},
        format="json",
    )
    assert repeat_complete.status_code == 400

    maintenance_request = MaintenanceRequest.objects.get(pk=request_id)
    maintenance_request.refresh_from_db()
    assert maintenance_request.status == MaintenanceRequest.Status.COMPLETED


@pytest.mark.django_db
def test_work_order_cancel_closes_request(api_client, base):
    api_client.force_authenticate(base["admin"])
    request_response = create_request(api_client, base, title="Broken door")
    request_id = request_response.data["id"]
    work_order_response = api_client.post(
        f"/api/v1/maintenance/requests/{request_id}/create_work_order/",
        {"assigned_to": str(base["employee"].id)},
        format="json",
    )
    work_order_id = work_order_response.data["id"]

    cancelled = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order_id}/cancel/",
        {"notes": "Vendor unavailable"},
        format="json",
    )
    assert cancelled.status_code == 200
    assert cancelled.data["status"] == WorkOrder.Status.CANCELLED

    denied_assign = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order_id}/assign/",
        {"assigned_to": str(base["employee"].id)},
        format="json",
    )
    assert denied_assign.status_code == 400

    maintenance_request = MaintenanceRequest.objects.get(pk=request_id)
    maintenance_request.refresh_from_db()
    assert maintenance_request.status == MaintenanceRequest.Status.CANCELLED


@pytest.mark.django_db
def test_maintenance_scope_and_authorization_are_enforced(api_client, base):
    other_inst = Institution.objects.create(code="OTH", name="Other Maintenance Inst")
    other_campus = Campus.objects.create(
        institution=other_inst, code="MAIN", name="Other Main"
    )
    other_employee = Employee.objects.create(
        institution=other_inst,
        campus=other_campus,
        employee_number="EMP-OTH-001",
        first_name="Other",
        last_name="Technician",
        status=Employee.Status.ACTIVE,
    )
    other_category = AssetCategory.objects.create(
        institution=other_inst, code="OTH-CAT", name="Other Category"
    )
    other_asset = Asset.objects.create(
        institution=other_inst,
        campus=other_campus,
        category=other_category,
        asset_tag="OTH-ASSET-001",
        name="Other Projector",
    )
    api_client.force_authenticate(base["admin"])

    cross_scope_asset = create_request(
        api_client, base, title="Cross-scope asset", asset=other_asset
    )
    assert cross_scope_asset.status_code in {403, 404}

    local_request = create_request(api_client, base, title="Local request")
    request_id = local_request.data["id"]
    cross_scope_assignee = api_client.post(
        f"/api/v1/maintenance/requests/{request_id}/create_work_order/",
        {"assigned_to": str(other_employee.id)},
        format="json",
    )
    assert cross_scope_assignee.status_code == 400

    api_client.force_authenticate(base["parent"])
    denied = api_client.get("/api/v1/maintenance/requests/")
    assert denied.status_code in {403, 404}


def make_part_stock(institution, campus, quantity=Decimal("10.000")):
    item = InventoryItem.objects.create(
        institution=institution,
        sku="PART-001",
        name="Replacement filter",
        unit_of_measure="each",
        item_type=InventoryItem.ItemType.STOCK_MANAGED,
    )
    store = Store.objects.create(
        institution=institution, campus=campus, code="MNT-STORE", name="Maintenance Store"
    )
    StockBalance.objects.create(
        institution=institution,
        campus=campus,
        item=item,
        store=store,
        quantity_on_hand=quantity,
    )
    return item, store


def make_assigned_work_order(api_client, base, title):
    request_response = create_request(api_client, base, title=title)
    assert request_response.status_code == 201
    work_order_response = api_client.post(
        f"/api/v1/maintenance/requests/{request_response.data['id']}/create_work_order/",
        {"assigned_to": str(base["employee"].id)},
        format="json",
    )
    assert work_order_response.status_code == 201
    return WorkOrder.objects.get(pk=work_order_response.data["id"])


def make_dispatched_work_order(api_client, base, title):
    work_order = make_assigned_work_order(api_client, base, title)
    dispatched = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/dispatch/",
        {"provider": "FixIt Ltd", "provider_reference": "PROV-CB-001"},
        format="json",
    )
    assert dispatched.status_code == 201
    return work_order, WorkOrderDispatch.objects.get(work_order=work_order)


@pytest.mark.django_db
def test_work_order_part_issue_decrements_stock_and_captures_cost(api_client, base):
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Replace filter")
    item, store = make_part_stock(base["inst"], base["campus"])

    issued = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/issue-part/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "quantity": "2.500",
            "unit_cost": "12.50",
            "notes": "Two filters used",
        },
        format="json",
    )
    assert issued.status_code == 201
    assert issued.data["quantity"] == "2.500"
    assert issued.data["unit_cost"] == "12.50"

    balance = StockBalance.objects.get(item=item, store=store)
    assert balance.quantity_on_hand == Decimal("7.500")
    movement = StockMovement.objects.get(reference_type="maintenance-work-order")
    assert movement.movement_type == StockMovement.MovementType.ISSUE
    assert movement.direction == StockMovement.Direction.OUT
    assert movement.reference_id == str(work_order.id)
    assert WorkOrderPartIssue.objects.filter(work_order=work_order).count() == 1

    detail = api_client.get(f"/api/v1/maintenance/work-orders/{work_order.id}/")
    assert detail.status_code == 200
    assert detail.data["parts_cost"] == "31.25"
    listed = api_client.get("/api/v1/maintenance/work-order-parts/")
    assert listed.status_code == 200
    assert listed.data["count"] == 1


@pytest.mark.django_db
def test_work_order_part_issue_rejects_insufficient_and_closed_states(api_client, base):
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Replace belt")
    item, store = make_part_stock(base["inst"], base["campus"], quantity=Decimal("1.000"))

    too_many = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/issue-part/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "quantity": "2.000",
            "unit_cost": "5.00",
        },
        format="json",
    )
    assert too_many.status_code == 400
    assert WorkOrderPartIssue.objects.count() == 0
    assert StockMovement.objects.filter(reference_type="maintenance-work-order").count() == 0

    completed = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/complete/",
        {"actual_cost": "50.00"},
        format="json",
    )
    assert completed.status_code == 200
    closed_issue = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/issue-part/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "quantity": "1.000",
            "unit_cost": "5.00",
        },
        format="json",
    )
    assert closed_issue.status_code == 400


@pytest.mark.django_db
def test_work_order_part_issue_enforces_scope_and_permissions(api_client, base):
    other_inst = Institution.objects.create(code="MNT-OTH", name="Other Parts Inst")
    other_campus = Campus.objects.create(
        institution=other_inst, code="MAIN", name="Other Main"
    )
    foreign_item, foreign_store = make_part_stock(other_inst, other_campus, Decimal("5.000"))
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Cross-scope parts")

    cross_scope = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/issue-part/",
        {
            "item": str(foreign_item.id),
            "store": str(foreign_store.id),
            "quantity": "1.000",
            "unit_cost": "5.00",
        },
        format="json",
    )
    assert cross_scope.status_code == 400
    assert WorkOrderPartIssue.objects.count() == 0

    api_client.force_authenticate(base["parent"])
    denied = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/issue-part/",
        {},
        format="json",
    )
    assert denied.status_code in {403, 404}


@override_settings(
    MAINTENANCE_GL_POSTING_ENABLED=True,
    MAINTENANCE_GL_EXPENSE_ACCOUNT="MNT-EXP",
    MAINTENANCE_GL_PAYABLE_ACCOUNT="MNT-PAY",
)
@pytest.mark.django_db
def test_work_order_completion_posts_gl_journal(api_client, base):
    expense = LedgerAccount.objects.create(
        institution=base["inst"],
        code="MNT-EXP",
        name="Maintenance Expense",
        account_type=LedgerAccount.Type.EXPENSE,
    )
    payable = LedgerAccount.objects.create(
        institution=base["inst"],
        code="MNT-PAY",
        name="Maintenance Payable",
        account_type=LedgerAccount.Type.LIABILITY,
    )
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Repair projector")

    completed = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/complete/",
        {"actual_cost": "80.00", "notes": "Repair completed"},
        format="json",
    )
    assert completed.status_code == 200

    work_order.refresh_from_db()
    entry = work_order.journal_entry
    assert entry is not None
    assert entry.status == JournalEntry.Status.POSTED
    assert entry.source_type == "maintenance.WorkOrder"
    assert entry.source_id == str(work_order.id)
    assert entry.idempotency_key == f"maintenance-work-order-{work_order.id}"
    assert entry.campus_id == base["campus"].id
    assert entry.lines.get(account=expense).debit == Decimal("80.00")
    assert entry.lines.get(account=payable).credit == Decimal("80.00")
    assert str(completed.data["journal_entry"]) == str(entry.id)

    repeated = post_work_order_to_gl(work_order=work_order, actor=base["admin"])
    assert repeated.id == entry.id
    assert JournalEntry.objects.filter(institution=base["inst"]).count() == 1


@override_settings(
    MAINTENANCE_GL_POSTING_ENABLED=True,
    MAINTENANCE_GL_EXPENSE_ACCOUNT="MNT-EXP",
    MAINTENANCE_GL_PAYABLE_ACCOUNT="MNT-PAY",
)
@pytest.mark.django_db
def test_work_order_completion_uses_parts_cost_when_actual_cost_omitted(
    api_client, base
):
    expense = LedgerAccount.objects.create(
        institution=base["inst"],
        code="MNT-EXP",
        name="Maintenance Expense",
        account_type=LedgerAccount.Type.EXPENSE,
    )
    payable = LedgerAccount.objects.create(
        institution=base["inst"],
        code="MNT-PAY",
        name="Maintenance Payable",
        account_type=LedgerAccount.Type.LIABILITY,
    )
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Replace filters")
    item, store = make_part_stock(base["inst"], base["campus"])
    issued = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/issue-part/",
        {
            "item": str(item.id),
            "store": str(store.id),
            "quantity": "2.500",
            "unit_cost": "12.50",
        },
        format="json",
    )
    assert issued.status_code == 201

    completed = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/complete/",
        {},
        format="json",
    )
    assert completed.status_code == 200

    work_order.refresh_from_db()
    assert work_order.actual_cost == Decimal("31.25")
    entry = work_order.journal_entry
    assert entry is not None
    assert entry.lines.get(account=expense).debit == Decimal("31.25")
    assert entry.lines.get(account=payable).credit == Decimal("31.25")


@override_settings(
    MAINTENANCE_GL_POSTING_ENABLED=True,
    MAINTENANCE_GL_EXPENSE_ACCOUNT="MISSING-MNT-EXP",
    MAINTENANCE_GL_PAYABLE_ACCOUNT="MISSING-MNT-PAY",
)
@pytest.mark.django_db
def test_work_order_completion_without_gl_accounts_still_completes(api_client, base):
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "No GL accounts")

    completed = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/complete/",
        {"actual_cost": "50.00"},
        format="json",
    )
    assert completed.status_code == 200

    work_order.refresh_from_db()
    assert work_order.status == WorkOrder.Status.COMPLETED
    assert work_order.journal_entry_id is None
    assert JournalEntry.objects.count() == 0


@pytest.mark.django_db
def test_work_order_dispatch_records_provider_and_acknowledgement(api_client, base):
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Dispatch repair")

    dispatched = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/dispatch/",
        {
            "provider": "FixIt Ltd",
            "provider_reference": "PROV-001",
            "notes": "Callout dispatched",
        },
        format="json",
    )
    assert dispatched.status_code == 201
    assert dispatched.data["provider"] == "FixIt Ltd"
    assert dispatched.data["provider_ref"] == "PROV-001"
    assert dispatched.data["status"] == WorkOrderDispatch.Status.DISPATCHED

    dispatch = WorkOrderDispatch.objects.get(work_order=work_order)
    work_order.refresh_from_db()
    assert work_order.vendor == "FixIt Ltd"
    assert WorkOrderUpdate.objects.filter(
        work_order=work_order, note="Callout dispatched"
    ).exists()

    repeated = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/dispatch/",
        {"provider": "FixIt Ltd", "provider_reference": "PROV-001"},
        format="json",
    )
    assert repeated.status_code == 201
    assert WorkOrderDispatch.objects.filter(work_order=work_order).count() == 1

    conflicting = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/dispatch/",
        {"provider": "Other Vendor"},
        format="json",
    )
    assert conflicting.status_code == 400

    acknowledged = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/acknowledge-dispatch/",
        {"provider_reference": "PROV-ACK", "notes": "Provider accepted"},
        format="json",
    )
    assert acknowledged.status_code == 200
    dispatch.refresh_from_db()
    assert dispatch.status == WorkOrderDispatch.Status.ACKNOWLEDGED
    assert dispatch.provider_ref == "PROV-ACK"
    assert dispatch.acknowledged_at is not None

    repeated_ack = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/acknowledge-dispatch/",
        {},
        format="json",
    )
    assert repeated_ack.status_code == 200

    listed = api_client.get("/api/v1/maintenance/work-order-dispatches/")
    assert listed.status_code == 200
    assert listed.data["count"] == 1

    api_client.force_authenticate(base["parent"])
    denied = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/dispatch/",
        {"provider": "Parent Vendor"},
        format="json",
    )
    assert denied.status_code in {403, 404}


@override_settings(
    MAINTENANCE_PROVIDER_DISPATCH_ENABLED=True,
    MAINTENANCE_PROVIDER_DISPATCH_URL="https://provider.example/dispatch",
    MAINTENANCE_PROVIDER_DISPATCH_TOKEN="provider-token",
)
@pytest.mark.django_db
def test_work_order_dispatch_delivers_to_provider_adapter(
    api_client, base, monkeypatch
):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request, timeout))
        return FakeProviderResponse(status=202)

    monkeypatch.setattr(
        "apps.maintenance.provider_dispatch.urlopen",
        fake_urlopen,
    )
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Provider adapter")

    dispatched = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/dispatch/",
        {
            "provider": "FixIt Ltd",
            "provider_reference": "PROV-ADAPTER-001",
        },
        format="json",
    )
    assert dispatched.status_code == 201
    assert dispatched.data["status"] == WorkOrderDispatch.Status.DISPATCHED
    assert dispatched.data["delivery_attempted_at"] is not None
    assert dispatched.data["delivery_error"] == ""
    assert len(calls) == 1

    request, timeout = calls[0]
    assert request.full_url == "https://provider.example/dispatch"
    assert timeout == 10
    assert request.get_header("Authorization") == "Bearer provider-token"
    assert request.get_header("Idempotency-key") == str(dispatched.data["id"])
    payload = json.loads(request.data.decode("utf-8"))
    assert payload["event"] == "maintenance.work_order.dispatched"
    assert payload["work_order_id"] == str(work_order.id)
    assert payload["provider"] == "FixIt Ltd"
    assert payload["provider_reference"] == "PROV-ADAPTER-001"

    repeated = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/dispatch/",
        {
            "provider": "FixIt Ltd",
            "provider_reference": "PROV-ADAPTER-001",
        },
        format="json",
    )
    assert repeated.status_code == 201
    assert len(calls) == 1


@override_settings(
    MAINTENANCE_PROVIDER_DISPATCH_ENABLED=True,
    MAINTENANCE_PROVIDER_DISPATCH_URL="https://provider.example/dispatch",
)
@pytest.mark.django_db
def test_failed_provider_delivery_is_recorded_and_retried(
    api_client, base, monkeypatch
):
    calls = []

    def failing_urlopen(request, timeout):
        calls.append((request, timeout))
        raise URLError("provider offline")

    monkeypatch.setattr(
        "apps.maintenance.provider_dispatch.urlopen",
        failing_urlopen,
    )
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Provider retry")

    failed = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/dispatch/",
        {"provider": "FixIt Ltd", "provider_reference": "PROV-RETRY-001"},
        format="json",
    )
    assert failed.status_code == 201
    assert failed.data["status"] == WorkOrderDispatch.Status.FAILED
    assert failed.data["delivery_attempted_at"] is not None
    assert "provider offline" in failed.data["delivery_error"]

    def succeeding_urlopen(request, timeout):
        calls.append((request, timeout))
        return FakeProviderResponse(status=200)

    monkeypatch.setattr(
        "apps.maintenance.provider_dispatch.urlopen",
        succeeding_urlopen,
    )
    retried = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/dispatch/",
        {"provider": "FixIt Ltd", "provider_reference": "PROV-RETRY-001"},
        format="json",
    )
    assert retried.status_code == 201
    assert retried.data["status"] == WorkOrderDispatch.Status.DISPATCHED
    assert retried.data["delivery_error"] == ""
    assert len(calls) == 2
    assert WorkOrderDispatch.objects.filter(work_order=work_order).count() == 1


@override_settings(
    MAINTENANCE_PROVIDER_DISPATCH_ENABLED=True,
    MAINTENANCE_PROVIDER_DISPATCH_URL="http://provider.example/dispatch",
)
@pytest.mark.django_db
def test_provider_dispatch_rejects_unsafe_url(api_client, base, monkeypatch):
    def unexpected_urlopen(request, timeout):
        raise AssertionError("unsafe provider URL must not be called")

    monkeypatch.setattr(
        "apps.maintenance.provider_dispatch.urlopen",
        unexpected_urlopen,
    )
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Unsafe provider")

    dispatched = api_client.post(
        f"/api/v1/maintenance/work-orders/{work_order.id}/dispatch/",
        {"provider": "FixIt Ltd"},
        format="json",
    )
    assert dispatched.status_code == 201
    assert dispatched.data["status"] == WorkOrderDispatch.Status.FAILED
    assert dispatched.data["delivery_error"] == "provider_dispatch_url_unsafe"


@override_settings(
    MAINTENANCE_PROVIDER_CALLBACK_SECRET="maintenance-callback-secret",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
@pytest.mark.django_db
def test_maintenance_provider_webhook_is_signed_and_idempotent(api_client, base):
    api_client.force_authenticate(base["admin"])
    work_order, dispatch = make_dispatched_work_order(
        api_client, base, "Provider callback acknowledgement"
    )
    payload = {
        "event_id": "evt-maintenance-1",
        "dispatch": str(dispatch.id),
        "provider": "FixIt Ltd",
        "provider_reference": "PROV-CB-ACK",
        "status": "acknowledged",
        "detail": "Provider accepted",
    }
    body = json.dumps(payload, separators=(",", ":"))
    signature = provider_callback_signature(body)

    accepted = api_client.post(
        "/api/v1/maintenance/provider-webhook/receive/",
        data=body,
        content_type="application/json",
        HTTP_X_MAINTENANCE_SIGNATURE=signature,
    )
    assert accepted.status_code == 200
    event = WorkOrderDispatchEvent.objects.get(
        provider="FixIt Ltd", event_id="evt-maintenance-1"
    )
    assert event.dispatch_id == dispatch.id
    assert event.status == "acknowledged"
    dispatch.refresh_from_db()
    assert dispatch.status == WorkOrderDispatch.Status.ACKNOWLEDGED
    assert dispatch.provider_ref == "PROV-CB-ACK"
    assert dispatch.acknowledged_at is not None
    assert WorkOrderUpdate.objects.filter(
        work_order=work_order, note="Provider accepted"
    ).exists()

    repeated = api_client.post(
        "/api/v1/maintenance/provider-webhook/receive/",
        data=body,
        content_type="application/json",
        HTTP_X_MAINTENANCE_SIGNATURE=signature,
    )
    assert repeated.status_code == 200
    assert WorkOrderDispatchEvent.objects.count() == 1

    listed = api_client.get("/api/v1/maintenance/work-order-dispatch-events/")
    assert listed.status_code == 200
    assert listed.data["count"] == 1

    rejected_body = json.dumps(
        {**payload, "event_id": "evt-maintenance-2"}, separators=(",", ":")
    )
    rejected = api_client.post(
        "/api/v1/maintenance/provider-webhook/receive/",
        data=rejected_body,
        content_type="application/json",
        HTTP_X_MAINTENANCE_SIGNATURE="bad-signature",
    )
    assert rejected.status_code == 400
    assert WorkOrderDispatchEvent.objects.count() == 1

    mismatch_body = json.dumps(
        {
            **payload,
            "event_id": "evt-maintenance-3",
            "provider": "Other Vendor",
        },
        separators=(",", ":"),
    )
    mismatch = api_client.post(
        "/api/v1/maintenance/provider-webhook/receive/",
        data=mismatch_body,
        content_type="application/json",
        HTTP_X_MAINTENANCE_SIGNATURE=provider_callback_signature(mismatch_body),
    )
    assert mismatch.status_code == 400
    assert WorkOrderDispatchEvent.objects.count() == 1


@override_settings(
    MAINTENANCE_PROVIDER_CALLBACK_SECRET="maintenance-callback-secret",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
@pytest.mark.django_db
def test_maintenance_provider_webhook_records_failure(api_client, base):
    api_client.force_authenticate(base["admin"])
    work_order, dispatch = make_dispatched_work_order(
        api_client, base, "Provider callback failure"
    )
    payload = {
        "event_id": "evt-maintenance-failed",
        "dispatch": str(dispatch.id),
        "status": "failed",
        "detail": "Provider declined the callout",
    }
    body = json.dumps(payload, separators=(",", ":"))
    response = api_client.post(
        "/api/v1/maintenance/provider-webhook/receive/",
        data=body,
        content_type="application/json",
        HTTP_X_MAINTENANCE_SIGNATURE=provider_callback_signature(body),
    )
    assert response.status_code == 200
    dispatch.refresh_from_db()
    assert dispatch.status == WorkOrderDispatch.Status.FAILED
    assert dispatch.delivery_error == "Provider declined the callout"
    assert WorkOrderUpdate.objects.filter(
        work_order=work_order, note="Provider declined the callout"
    ).exists()


@pytest.mark.django_db
def test_work_order_sla_due_and_reminder_is_sent_once(api_client, base):
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "SLA repair")
    assert work_order.sla_due_at is not None
    remaining = work_order.sla_due_at - timezone.now()
    assert timedelta(hours=7) < remaining < timedelta(hours=9)

    work_order.sla_due_at = timezone.now() + timedelta(minutes=30)
    work_order.save(update_fields=["sla_due_at"])

    reminders = api_client.post(
        "/api/v1/maintenance/work-orders/send-sla-reminders/",
        {"window_minutes": 60},
        format="json",
    )
    assert reminders.status_code == 200
    assert reminders.data["count"] == 1

    notification = Notification.objects.get(template_code="maintenance-sla-reminder")
    assert notification.recipient_user_id == base["technician"].id
    assert notification.channel == "in_app"
    assert notification.status == Notification.Status.SENT
    assert notification.payload["work_order_id"] == str(work_order.id)

    work_order.refresh_from_db()
    assert work_order.sla_reminder_at is not None

    repeated = api_client.post(
        "/api/v1/maintenance/work-orders/send-sla-reminders/",
        {"window_minutes": 60},
        format="json",
    )
    assert repeated.status_code == 200
    assert repeated.data["count"] == 0
    assert Notification.objects.filter(
        template_code="maintenance-sla-reminder"
    ).count() == 1


@pytest.mark.django_db
def test_work_order_sla_reminder_skips_closed_orders(api_client, base):
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Closed SLA repair")
    work_order.status = WorkOrder.Status.CANCELLED
    work_order.sla_due_at = timezone.now() - timedelta(hours=1)
    work_order.save(update_fields=["status", "sla_due_at"])

    reminders = api_client.post(
        "/api/v1/maintenance/work-orders/send-sla-reminders/",
        {"window_minutes": 60},
        format="json",
    )
    assert reminders.status_code == 200
    assert reminders.data["count"] == 0
    assert Notification.objects.count() == 0


def test_maintenance_sla_reminder_is_scheduled():
    entry = settings.CELERY_BEAT_SCHEDULE["maintenance-send-sla-reminders"]
    assert entry["task"] == "maintenance.send_sla_reminders"
    assert entry["schedule"].total_seconds() >= 60


@pytest.mark.django_db
def test_scheduled_sla_reminder_task_sends_once(api_client, base):
    api_client.force_authenticate(base["admin"])
    work_order = make_assigned_work_order(api_client, base, "Scheduled SLA repair")
    work_order.sla_due_at = timezone.now() + timedelta(minutes=30)
    work_order.save(update_fields=["sla_due_at"])

    first = send_sla_reminders_task()
    assert first["count"] == 1
    assert Notification.objects.filter(
        template_code="maintenance-sla-reminder"
    ).count() == 1

    second = send_sla_reminders_task()
    assert second["count"] == 0
    assert Notification.objects.filter(
        template_code="maintenance-sla-reminder"
    ).count() == 1
