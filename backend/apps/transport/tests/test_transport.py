from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.employees.models import Employee
from apps.institutions.models import Campus, Institution
from apps.permissions.models import Role, UserRole
from apps.permissions.roles import INSTITUTION_ADMIN, PARENT_GUARDIAN
from apps.students.models import Student
from apps.transport.models import (
    Route,
    RouteStop,
    StudentRouteAssignment,
    TransportStaff,
    Vehicle,
    VehicleFuelLog,
)

TRANSPORT_OFFICER = "Transport Officer"


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def base(db):
    inst = Institution.objects.create(code="TRN", name="Transport Inst")
    campus = Campus.objects.create(institution=inst, code="MAIN", name="Main")
    User = get_user_model()
    admin = User.objects.create_user(
        email="trn-admin@test.com", password="pass12345", institution=inst, campus=campus
    )
    transport_user = User.objects.create_user(
        email="trn-officer@test.com", password="pass12345", institution=inst, campus=campus
    )
    parent = User.objects.create_user(
        email="trn-parent@test.com", password="pass12345", institution=inst, campus=campus
    )
    for role_name, is_system in (
        (INSTITUTION_ADMIN, True),
        (PARENT_GUARDIAN, True),
        (TRANSPORT_OFFICER, False),
    ):
        Role.objects.get_or_create(
            name=role_name, defaults={"is_system": is_system}
        )
    UserRole.objects.create(user=admin, role=Role.objects.get(name=INSTITUTION_ADMIN))
    UserRole.objects.create(
        user=transport_user, role=Role.objects.get(name=TRANSPORT_OFFICER)
    )
    UserRole.objects.create(user=parent, role=Role.objects.get(name=PARENT_GUARDIAN))
    employee = Employee.objects.create(
        institution=inst,
        campus=campus,
        employee_number="EMP-TRN-001",
        first_name="Trans",
        last_name="Port",
        status=Employee.Status.ACTIVE,
    )
    return {
        "inst": inst,
        "campus": campus,
        "admin": admin,
        "transport_user": transport_user,
        "parent": parent,
        "employee": employee,
    }


def make_student(base, admission_number):
    return Student.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        admission_number=admission_number,
        first_name="Student",
        last_name=admission_number,
        date_of_birth=date(2010, 1, 1),
        status=Student.LifecycleStatus.ACTIVE,
        admission_date=timezone.localdate(),
    )


def make_route(base, code):
    return Route.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        code=code,
        name=f"Route {code}",
        origin="Main Gate",
        destination="Town",
    )


def make_vehicle(base, registration_number):
    return Vehicle.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        registration_number=registration_number,
        make="Toyota",
        vehicle_model="Coaster",
        capacity=30,
    )


def make_stop(base, route, sequence, name):
    return RouteStop.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        route=route,
        name=name,
        sequence=sequence,
    )


@pytest.mark.django_db
def test_admin_can_create_transport_records_and_set_vehicle_status(api_client, base):
    api_client.force_authenticate(base["admin"])
    vehicle_response = api_client.post(
        "/api/v1/transport/vehicles/",
        {
            "registration_number": "TRN-001",
            "make": "Toyota",
            "vehicle_model": "Coaster",
            "capacity": 30,
        },
        format="json",
    )
    assert vehicle_response.status_code == 201
    vehicle_id = vehicle_response.data["id"]

    staff_response = api_client.post(
        "/api/v1/transport/staff/",
        {"employee": str(base["employee"].id), "staff_type": "driver"},
        format="json",
    )
    assert staff_response.status_code == 201
    assert TransportStaff.objects.filter(employee=base["employee"]).exists()

    route_response = api_client.post(
        "/api/v1/transport/routes/",
        {"code": "R-API", "name": "API Route", "origin": "School", "destination": "Town"},
        format="json",
    )
    assert route_response.status_code == 201
    route_id = route_response.data["id"]

    stop_response = api_client.post(
        "/api/v1/transport/route-stops/",
        {"route": route_id, "name": "Town Stop", "sequence": 1},
        format="json",
    )
    assert stop_response.status_code == 201

    status_response = api_client.post(
        f"/api/v1/transport/vehicles/{vehicle_id}/set_status/",
        {"status": "maintenance", "notes": "Scheduled inspection"},
        format="json",
    )
    assert status_response.status_code == 200
    vehicle = Vehicle.objects.get(pk=vehicle_id)
    vehicle.refresh_from_db()
    assert vehicle.status == Vehicle.Status.MAINTENANCE
    assert "Scheduled inspection" in vehicle.notes


@pytest.mark.django_db
def test_transport_assignment_lifecycle_enforces_one_active_assignment(api_client, base):
    student = make_student(base, "TRN-ST-001")
    route = make_route(base, "R-01")
    pickup_stop = make_stop(base, route, 1, "Pickup")
    dropoff_stop = make_stop(base, route, 2, "Dropoff")
    second_route = make_route(base, "R-02")
    api_client.force_authenticate(base["transport_user"])

    payload = {
        "student": str(student.id),
        "route": str(route.id),
        "pickup_stop": str(pickup_stop.id),
        "dropoff_stop": str(dropoff_stop.id),
        "notes": "First assignment",
    }
    response = api_client.post(
        "/api/v1/transport/student-assignments/", payload, format="json"
    )
    assert response.status_code == 201
    assignment = StudentRouteAssignment.objects.get(pk=response.data["id"])
    assert assignment.status == StudentRouteAssignment.Status.ACTIVE
    assert assignment.created_by_id == base["transport_user"].id

    duplicate = api_client.post(
        "/api/v1/transport/student-assignments/", payload, format="json"
    )
    assert duplicate.status_code == 400

    unassign = api_client.post(
        f"/api/v1/transport/student-assignments/{assignment.id}/unassign/",
        {"notes": "Route changed"},
        format="json",
    )
    assert unassign.status_code == 200
    assignment.refresh_from_db()
    assert assignment.status == StudentRouteAssignment.Status.CANCELLED
    assert assignment.effective_end is not None

    reassignment = api_client.post(
        "/api/v1/transport/student-assignments/",
        {"student": str(student.id), "route": str(second_route.id)},
        format="json",
    )
    assert reassignment.status_code == 201


@pytest.mark.django_db
def test_transport_assignment_rejects_cross_scope_and_wrong_route_stop(api_client, base):
    student = make_student(base, "TRN-ST-002")
    route = make_route(base, "R-03")
    other_route = make_route(base, "R-04")
    other_stop = make_stop(base, other_route, 1, "Other Route Stop")
    other_inst = Institution.objects.create(code="OTH", name="Other Inst")
    other_campus = Campus.objects.create(
        institution=other_inst, code="MAIN", name="Other Main"
    )
    other_student = Student.objects.create(
        institution=other_inst,
        campus=other_campus,
        admission_number="OTH-ST-001",
        first_name="Other",
        last_name="Student",
        date_of_birth=date(2010, 1, 1),
        status=Student.LifecycleStatus.ACTIVE,
        admission_date=timezone.localdate(),
    )
    api_client.force_authenticate(base["admin"])

    wrong_stop = api_client.post(
        "/api/v1/transport/student-assignments/",
        {
            "student": str(student.id),
            "route": str(route.id),
            "pickup_stop": str(other_stop.id),
        },
        format="json",
    )
    assert wrong_stop.status_code == 400

    cross_scope = api_client.post(
        "/api/v1/transport/student-assignments/",
        {"student": str(other_student.id), "route": str(route.id)},
        format="json",
    )
    assert cross_scope.status_code in {403, 404}


@pytest.mark.django_db
def test_transport_fuel_log_records_cost_and_is_read_only(api_client, base):
    vehicle = make_vehicle(base, "TRN-FUEL-001")
    api_client.force_authenticate(base["admin"])
    response = api_client.post(
        "/api/v1/transport/fuel-logs/",
        {
            "vehicle": str(vehicle.id),
            "logged_on": timezone.localdate().isoformat(),
            "odometer_reading": 1200,
            "fuel_type": "diesel",
            "litres": "40.500",
            "unit_cost": "1.50",
            "station": "Main Station",
            "receipt_reference": "FUEL-001",
            "notes": "Weekly refill",
        },
        format="json",
    )
    assert response.status_code == 201
    fuel_log = VehicleFuelLog.objects.get(pk=response.data["id"])
    assert fuel_log.institution_id == base["inst"].id
    assert fuel_log.campus_id == base["campus"].id
    assert fuel_log.total_cost == Decimal("60.75")
    assert fuel_log.created_by_id == base["admin"].id

    listing = api_client.get("/api/v1/transport/fuel-logs/")
    assert listing.status_code == 200
    assert listing.data["count"] == 1

    detail_url = f"/api/v1/transport/fuel-logs/{fuel_log.id}/"
    assert api_client.get(detail_url).status_code == 200
    patch_response = api_client.patch(
        detail_url, {"notes": "Changed"}, format="json"
    )
    assert patch_response.status_code == 405
    assert api_client.delete(detail_url).status_code == 405


@pytest.mark.django_db
def test_transport_fuel_log_rejects_regression_and_chronology_errors(api_client, base):
    vehicle = make_vehicle(base, "TRN-FUEL-002")
    api_client.force_authenticate(base["admin"])
    today = timezone.localdate()
    first = api_client.post(
        "/api/v1/transport/fuel-logs/",
        {
            "vehicle": str(vehicle.id),
            "logged_on": today.isoformat(),
            "odometer_reading": 2000,
            "fuel_type": "petrol",
            "litres": "30.000",
            "unit_cost": "1.60",
        },
        format="json",
    )
    assert first.status_code == 201

    regression = api_client.post(
        "/api/v1/transport/fuel-logs/",
        {
            "vehicle": str(vehicle.id),
            "logged_on": today.isoformat(),
            "odometer_reading": 1999,
            "fuel_type": "petrol",
            "litres": "20.000",
            "unit_cost": "1.60",
        },
        format="json",
    )
    assert regression.status_code == 400
    assert "odometer_reading" in regression.data["errors"]

    backdated = api_client.post(
        "/api/v1/transport/fuel-logs/",
        {
            "vehicle": str(vehicle.id),
            "logged_on": (today - timedelta(days=1)).isoformat(),
            "odometer_reading": 2100,
            "fuel_type": "petrol",
            "litres": "20.000",
            "unit_cost": "1.60",
        },
        format="json",
    )
    assert backdated.status_code == 400
    assert "logged_on" in backdated.data["errors"]


@pytest.mark.django_db
def test_transport_fuel_log_rejects_cross_scope_and_invalid_amounts(api_client, base):
    vehicle = make_vehicle(base, "TRN-FUEL-003")
    other_inst = Institution.objects.create(code="OFT", name="Other Fuel Inst")
    other_campus = Campus.objects.create(
        institution=other_inst, code="MAIN", name="Other Fuel Main"
    )
    other_vehicle = Vehicle.objects.create(
        institution=other_inst,
        campus=other_campus,
        registration_number="OFT-FUEL-001",
        capacity=20,
    )
    api_client.force_authenticate(base["admin"])

    cross_scope = api_client.post(
        "/api/v1/transport/fuel-logs/",
        {
            "vehicle": str(other_vehicle.id),
            "odometer_reading": 100,
            "fuel_type": "diesel",
            "litres": "10.000",
            "unit_cost": "1.50",
        },
        format="json",
    )
    assert cross_scope.status_code in {403, 404}

    zero_litres = api_client.post(
        "/api/v1/transport/fuel-logs/",
        {
            "vehicle": str(vehicle.id),
            "odometer_reading": 100,
            "fuel_type": "diesel",
            "litres": "0.000",
            "unit_cost": "1.50",
        },
        format="json",
    )
    assert zero_litres.status_code == 400
    assert "litres" in zero_litres.data["errors"]

    zero_cost = api_client.post(
        "/api/v1/transport/fuel-logs/",
        {
            "vehicle": str(vehicle.id),
            "odometer_reading": 100,
            "fuel_type": "diesel",
            "litres": "10.000",
            "unit_cost": "0.00",
        },
        format="json",
    )
    assert zero_cost.status_code == 400
    assert "unit_cost" in zero_cost.data["errors"]


@pytest.mark.django_db
def test_parent_cannot_access_transport_apis(api_client, base):
    api_client.force_authenticate(base["parent"])
    response = api_client.get("/api/v1/transport/vehicles/")
    assert response.status_code in {403, 404}
    assert not Vehicle.objects.exists()
