from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.employees.models import Employee
from apps.hostel.models import (
    Hostel,
    HostelAttendance,
    HostelBed,
    HostelIncident,
    HostelOccupancy,
    HostelRoom,
    HostelRoommatePreference,
    HostelWarden,
)
from apps.institutions.models import Campus, Institution
from apps.permissions.models import Role, UserRole
from apps.permissions.roles import INSTITUTION_ADMIN, PARENT_GUARDIAN
from apps.students.models import Student


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def base(db):
    inst = Institution.objects.create(code="HOS", name="Hostel Inst")
    campus = Campus.objects.create(institution=inst, code="MAIN", name="Main")
    User = get_user_model()
    admin = User.objects.create_user(
        email="hos-admin@test.com", password="pass12345", institution=inst, campus=campus
    )
    parent = User.objects.create_user(
        email="hos-parent@test.com", password="pass12345", institution=inst, campus=campus
    )
    for role_name in (INSTITUTION_ADMIN, PARENT_GUARDIAN):
        Role.objects.get_or_create(name=role_name, defaults={"is_system": True})
    UserRole.objects.create(user=admin, role=Role.objects.get(name=INSTITUTION_ADMIN))
    UserRole.objects.create(user=parent, role=Role.objects.get(name=PARENT_GUARDIAN))
    employee = Employee.objects.create(
        institution=inst,
        campus=campus,
        employee_number="EMP-HOS-001",
        first_name="Hostel",
        last_name="Warden",
        status=Employee.Status.ACTIVE,
    )
    return {
        "inst": inst,
        "campus": campus,
        "admin": admin,
        "parent": parent,
        "employee": employee,
    }


def make_student(base, admission_number, gender=Student.Gender.MALE):
    return Student.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        admission_number=admission_number,
        first_name="Student",
        last_name=admission_number,
        date_of_birth=date(2010, 1, 1),
        gender=gender,
        status=Student.LifecycleStatus.ACTIVE,
        admission_date=timezone.localdate(),
    )


def make_hostel(base, code="H-API", gender_policy=Hostel.GenderPolicy.ANY):
    return Hostel.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        code=code,
        name=f"Hostel {code}",
        gender_policy=gender_policy,
    )


def make_room(base, hostel, room_number, capacity=2):
    return HostelRoom.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        hostel=hostel,
        room_number=room_number,
        capacity=capacity,
        room_type="standard",
    )


def make_bed(base, room, bed_label):
    return HostelBed.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        room=room,
        bed_label=bed_label,
    )


@pytest.mark.django_db
def test_admin_can_create_hostel_records_and_update_bed_status(api_client, base):
    api_client.force_authenticate(base["admin"])
    hostel_response = api_client.post(
        "/api/v1/hostel/hostels/",
        {"code": "H-CRUD", "name": "CRUD Hostel", "gender_policy": "any"},
        format="json",
    )
    assert hostel_response.status_code == 201
    hostel_id = hostel_response.data["id"]

    room_response = api_client.post(
        "/api/v1/hostel/rooms/",
        {"hostel": hostel_id, "room_number": "101", "capacity": 2},
        format="json",
    )
    assert room_response.status_code == 201
    room_id = room_response.data["id"]

    bed_response = api_client.post(
        "/api/v1/hostel/beds/", {"room": room_id, "bed_label": "A"}, format="json"
    )
    assert bed_response.status_code == 201
    bed_id = bed_response.data["id"]

    warden_response = api_client.post(
        "/api/v1/hostel/wardens/",
        {"hostel": hostel_id, "employee": str(base["employee"].id), "role": "warden"},
        format="json",
    )
    assert warden_response.status_code == 201
    assert HostelWarden.objects.filter(hostel_id=hostel_id).exists()

    status_response = api_client.post(
        f"/api/v1/hostel/beds/{bed_id}/set_status/",
        {"status": "maintenance", "notes": "Mattress replacement"},
        format="json",
    )
    assert status_response.status_code == 200
    bed = HostelBed.objects.get(pk=bed_id)
    bed.refresh_from_db()
    assert bed.status == HostelBed.Status.MAINTENANCE
    assert "Mattress replacement" in bed.notes


@pytest.mark.django_db
def test_hostel_allocation_lifecycle_enforces_single_active_occupancy(api_client, base):
    student = make_student(base, "HOS-ST-001")
    hostel = make_hostel(base)
    room = make_room(base, hostel, "201", capacity=2)
    bed_one = make_bed(base, room, "B1")
    bed_two = make_bed(base, room, "B2")
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        "/api/v1/hostel/occupancies/",
        {"student": str(student.id), "bed": str(bed_one.id), "notes": "First allocation"},
        format="json",
    )
    assert response.status_code == 201
    occupancy = HostelOccupancy.objects.get(pk=response.data["id"])
    assert occupancy.status == HostelOccupancy.Status.ACTIVE
    bed_one.refresh_from_db()
    assert bed_one.status == HostelBed.Status.OCCUPIED

    duplicate_student = api_client.post(
        "/api/v1/hostel/occupancies/",
        {"student": str(student.id), "bed": str(bed_two.id)},
        format="json",
    )
    assert duplicate_student.status_code == 400

    checkout = api_client.post(
        f"/api/v1/hostel/occupancies/{occupancy.id}/check_out/",
        {"notes": "Left hostel"},
        format="json",
    )
    assert checkout.status_code == 200
    occupancy.refresh_from_db()
    bed_one.refresh_from_db()
    assert occupancy.status == HostelOccupancy.Status.CHECKED_OUT
    assert occupancy.check_out_at is not None
    assert bed_one.status == HostelBed.Status.AVAILABLE

    reallocate = api_client.post(
        "/api/v1/hostel/occupancies/",
        {"student": str(student.id), "bed": str(bed_two.id)},
        format="json",
    )
    assert reallocate.status_code == 201


@pytest.mark.django_db
def test_hostel_allocation_enforces_capacity_gender_and_scope(api_client, base):
    first = make_student(base, "HOS-ST-002", Student.Gender.MALE)
    second = make_student(base, "HOS-ST-003", Student.Gender.FEMALE)
    third = make_student(base, "HOS-ST-004", Student.Gender.MALE)
    male_hostel = make_hostel(base, "H-M", Hostel.GenderPolicy.MALE)
    room = make_room(base, male_hostel, "301", capacity=1)
    bed_one = make_bed(base, room, "C1")
    bed_two = make_bed(base, room, "C2")
    other_inst = Institution.objects.create(code="OTH", name="Other Hostel Inst")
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
        gender=Student.Gender.MALE,
        status=Student.LifecycleStatus.ACTIVE,
        admission_date=timezone.localdate(),
    )
    api_client.force_authenticate(base["admin"])

    gender_denied = api_client.post(
        "/api/v1/hostel/occupancies/",
        {"student": str(second.id), "bed": str(bed_one.id)},
        format="json",
    )
    assert gender_denied.status_code == 400

    cross_scope = api_client.post(
        "/api/v1/hostel/occupancies/",
        {"student": str(other_student.id), "bed": str(bed_one.id)},
        format="json",
    )
    assert cross_scope.status_code in {403, 404}

    first_allocation = api_client.post(
        "/api/v1/hostel/occupancies/",
        {"student": str(first.id), "bed": str(bed_one.id)},
        format="json",
    )
    assert first_allocation.status_code == 201

    capacity_denied = api_client.post(
        "/api/v1/hostel/occupancies/",
        {"student": str(third.id), "bed": str(bed_two.id)},
        format="json",
    )
    assert capacity_denied.status_code == 400


@pytest.mark.django_db
def test_parent_cannot_access_hostel_apis(api_client, base):
    api_client.force_authenticate(base["parent"])
    response = api_client.get("/api/v1/hostel/hostels/")
    assert response.status_code in {403, 404}
    assert not Hostel.objects.exists()


@pytest.mark.django_db
def test_hostel_incident_lifecycle_and_scoped_links(api_client, base):
    student = make_student(base, "HOS-INC-001")
    hostel = make_hostel(base, "H-INC")
    room = make_room(base, hostel, "401")
    bed = make_bed(base, room, "D1")
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        "/api/v1/hostel/incidents/",
        {
            "hostel": str(hostel.id),
            "room": str(room.id),
            "bed": str(bed.id),
            "student": str(student.id),
            "incident_type": "discipline",
            "severity": "high",
            "description": "Late-night disturbance",
            "action_taken": "Warned",
        },
        format="json",
    )
    assert response.status_code == 201
    incident_id = response.data["id"]
    incident = HostelIncident.objects.get(pk=incident_id)
    assert incident.status == HostelIncident.Status.OPEN
    assert incident.reported_by_id == base["admin"].id
    assert incident.room_id == room.id

    investigating = api_client.post(
        f"/api/v1/hostel/incidents/{incident_id}/set_status/",
        {"status": "investigating", "notes": "Warden reviewing"},
        format="json",
    )
    assert investigating.status_code == 200
    resolved = api_client.post(
        f"/api/v1/hostel/incidents/{incident_id}/set_status/",
        {"status": "resolved", "action_taken": "Counselled"},
        format="json",
    )
    assert resolved.status_code == 200
    closed = api_client.post(
        f"/api/v1/hostel/incidents/{incident_id}/set_status/",
        {"status": "closed"},
        format="json",
    )
    assert closed.status_code == 200
    incident.refresh_from_db()
    assert incident.status == HostelIncident.Status.CLOSED
    assert incident.resolved_at is not None
    assert incident.closed_at is not None
    assert "Counselled" in incident.action_taken

    invalid = api_client.post(
        f"/api/v1/hostel/incidents/{incident_id}/set_status/",
        {"status": "open"},
        format="json",
    )
    assert invalid.status_code == 400
    immutable = api_client.patch(
        f"/api/v1/hostel/incidents/{incident_id}/",
        {"description": "Rewritten"},
        format="json",
    )
    assert immutable.status_code == 405


@pytest.mark.django_db
def test_hostel_incident_rejects_cross_scope_and_mismatched_links(api_client, base):
    hostel = make_hostel(base, "H-INC2")
    other_hostel = make_hostel(base, "H-INC3")
    room = make_room(base, hostel, "501")
    other_room = make_room(base, other_hostel, "502")
    bed = make_bed(base, other_room, "E1")
    other_inst = Institution.objects.create(code="HOS2", name="Other Hostel Inst 2")
    other_campus = Campus.objects.create(institution=other_inst, code="MAIN", name="Main")
    other_student = Student.objects.create(
        institution=other_inst,
        campus=other_campus,
        admission_number="HOS-OTH-INC",
        first_name="Other",
        last_name="Student",
        date_of_birth=date(2010, 1, 1),
        gender=Student.Gender.MALE,
        status=Student.LifecycleStatus.ACTIVE,
        admission_date=timezone.localdate(),
    )
    api_client.force_authenticate(base["admin"])

    mismatch = api_client.post(
        "/api/v1/hostel/incidents/",
        {
            "hostel": str(hostel.id),
            "room": str(room.id),
            "bed": str(bed.id),
            "incident_type": "safety",
            "description": "Broken window",
        },
        format="json",
    )
    assert mismatch.status_code == 400

    cross_scope = api_client.post(
        "/api/v1/hostel/incidents/",
        {
            "hostel": str(hostel.id),
            "student": str(other_student.id),
            "incident_type": "safety",
            "description": "Cross scope",
        },
        format="json",
    )
    assert cross_scope.status_code in {400, 403, 404}


@pytest.mark.django_db
def test_hostel_attendance_marking_and_status_correction(api_client, base):
    student = make_student(base, "HOS-ATT-001")
    hostel = make_hostel(base, "H-ATT")
    room = make_room(base, hostel, "601")
    bed = make_bed(base, room, "F1")
    api_client.force_authenticate(base["admin"])
    occupancy_response = api_client.post(
        "/api/v1/hostel/occupancies/",
        {"student": str(student.id), "bed": str(bed.id)},
        format="json",
    )
    assert occupancy_response.status_code == 201
    occupancy_id = occupancy_response.data["id"]

    response = api_client.post(
        "/api/v1/hostel/attendance/",
        {
            "occupancy": occupancy_id,
            "attendance_date": timezone.localdate().isoformat(),
            "period": "morning",
            "status": "present",
            "notes": "Roll call",
        },
        format="json",
    )
    assert response.status_code == 201
    attendance_id = response.data["id"]
    attendance = HostelAttendance.objects.get(pk=attendance_id)
    assert attendance.hostel_id == hostel.id
    assert attendance.marked_by_id == base["admin"].id
    assert attendance.status == HostelAttendance.Status.PRESENT

    duplicate = api_client.post(
        "/api/v1/hostel/attendance/",
        {
            "occupancy": occupancy_id,
            "attendance_date": timezone.localdate().isoformat(),
            "period": "morning",
            "status": "present",
        },
        format="json",
    )
    assert duplicate.status_code == 400

    corrected = api_client.post(
        f"/api/v1/hostel/attendance/{attendance_id}/set_status/",
        {"status": "late", "notes": "Arrived after roll call"},
        format="json",
    )
    assert corrected.status_code == 200
    attendance.refresh_from_db()
    assert attendance.status == HostelAttendance.Status.LATE
    assert "Arrived after roll call" in attendance.notes

    immutable = api_client.patch(
        f"/api/v1/hostel/attendance/{attendance_id}/",
        {"status": "present"},
        format="json",
    )
    assert immutable.status_code == 405


@pytest.mark.django_db
def test_hostel_attendance_rejects_invalid_scope_and_inactive_occupancy(
    api_client, base
):
    student = make_student(base, "HOS-ATT-002")
    hostel = make_hostel(base, "H-ATT2")
    room = make_room(base, hostel, "701")
    bed = make_bed(base, room, "G1")
    api_client.force_authenticate(base["admin"])
    occupancy_response = api_client.post(
        "/api/v1/hostel/occupancies/",
        {"student": str(student.id), "bed": str(bed.id)},
        format="json",
    )
    assert occupancy_response.status_code == 201
    occupancy_id = occupancy_response.data["id"]

    future = api_client.post(
        "/api/v1/hostel/attendance/",
        {
            "occupancy": occupancy_id,
            "attendance_date": (timezone.localdate() + timedelta(days=1)).isoformat(),
            "period": "night",
            "status": "present",
        },
        format="json",
    )
    assert future.status_code == 400

    other_inst = Institution.objects.create(code="HOS3", name="Other Hostel Inst 3")
    other_campus = Campus.objects.create(institution=other_inst, code="MAIN", name="Main")
    other_student = Student.objects.create(
        institution=other_inst,
        campus=other_campus,
        admission_number="HOS-OTH-ATT",
        first_name="Other",
        last_name="Student",
        date_of_birth=date(2010, 1, 1),
        gender=Student.Gender.MALE,
        status=Student.LifecycleStatus.ACTIVE,
        admission_date=timezone.localdate(),
    )
    other_hostel = Hostel.objects.create(
        institution=other_inst,
        campus=other_campus,
        code="H-OTH-ATT",
        name="Other Hostel",
    )
    other_room = HostelRoom.objects.create(
        institution=other_inst,
        campus=other_campus,
        hostel=other_hostel,
        room_number="801",
        capacity=1,
    )
    other_bed = HostelBed.objects.create(
        institution=other_inst,
        campus=other_campus,
        room=other_room,
        bed_label="H1",
    )
    other_occupancy = HostelOccupancy.objects.create(
        institution=other_inst,
        campus=other_campus,
        student=other_student,
        bed=other_bed,
    )
    cross_scope = api_client.post(
        "/api/v1/hostel/attendance/",
        {
            "occupancy": str(other_occupancy.id),
            "attendance_date": timezone.localdate().isoformat(),
            "period": "night",
            "status": "present",
        },
        format="json",
    )
    assert cross_scope.status_code in {403, 404}

    checkout = api_client.post(
        f"/api/v1/hostel/occupancies/{occupancy_id}/check_out/",
        {},
        format="json",
    )
    assert checkout.status_code == 200
    inactive = api_client.post(
        "/api/v1/hostel/attendance/",
        {
            "occupancy": occupancy_id,
            "attendance_date": timezone.localdate().isoformat(),
            "period": "night",
            "status": "present",
        },
        format="json",
    )
    assert inactive.status_code == 400

    api_client.force_authenticate(base["parent"])
    parent = api_client.get("/api/v1/hostel/attendance/")
    assert parent.status_code in {403, 404}
    assert not HostelAttendance.objects.exists()


@pytest.mark.django_db
def test_roommate_preferences_drive_scoped_suggestions(api_client, base):
    source = make_student(base, "HOS-RM-001")
    first = make_student(base, "HOS-RM-002")
    second = make_student(base, "HOS-RM-003")
    avoided = make_student(base, "HOS-RM-004")
    reverse_avoided = make_student(base, "HOS-RM-005", Student.Gender.FEMALE)
    neutral = make_student(base, "HOS-RM-006")
    hostel = make_hostel(base, "H-RM")
    room = make_room(base, hostel, "901", capacity=8)

    def occupy(student, label):
        bed = make_bed(base, room, label)
        HostelOccupancy.objects.create(
            institution=base["inst"],
            campus=base["campus"],
            student=student,
            bed=bed,
            status=HostelOccupancy.Status.ACTIVE,
        )
        bed.status = HostelBed.Status.OCCUPIED
        bed.save(update_fields=["status", "updated_at"])

    for student, label in (
        (source, "R1"),
        (first, "R2"),
        (second, "R3"),
        (avoided, "R4"),
        (reverse_avoided, "R5"),
        (neutral, "R6"),
    ):
        occupy(student, label)

    api_client.force_authenticate(base["admin"])
    for preferred, preference_type in (
        (first, "prefer"),
        (second, "prefer"),
        (avoided, "avoid"),
    ):
        response = api_client.post(
            "/api/v1/hostel/roommate-preferences/",
            {
                "student": str(source.id),
                "preferred_student": str(preferred.id),
                "preference_type": preference_type,
            },
            format="json",
        )
        assert response.status_code == 201
    response = api_client.post(
        "/api/v1/hostel/roommate-preferences/",
        {
            "student": str(reverse_avoided.id),
            "preferred_student": str(source.id),
            "preference_type": "avoid",
        },
        format="json",
    )
    assert response.status_code == 201

    suggestions = api_client.get(
        "/api/v1/hostel/roommate-preferences/suggest/",
        {"student": str(source.id)},
        format="json",
    )
    assert suggestions.status_code == 200
    suggestion_ids = {item["id"] for item in suggestions.data}
    assert str(first.id) in suggestion_ids
    assert str(second.id) in suggestion_ids
    assert str(avoided.id) not in suggestion_ids
    assert str(reverse_avoided.id) not in suggestion_ids
    assert [item["id"] for item in suggestions.data] == [
        str(first.id),
        str(second.id),
        str(neutral.id),
    ]
    assert next(item for item in suggestions.data if item["id"] == str(first.id))["preferred"]

    flipped = api_client.post(
        "/api/v1/hostel/roommate-preferences/",
        {
            "student": str(source.id),
            "preferred_student": str(first.id),
            "preference_type": "avoid",
        },
        format="json",
    )
    assert flipped.status_code == 201
    updated = api_client.get(
        "/api/v1/hostel/roommate-preferences/suggest/",
        {"student": str(source.id)},
        format="json",
    )
    assert [item["id"] for item in updated.data] == [str(second.id), str(neutral.id)]
    assert HostelRoommatePreference.objects.count() == 4


@pytest.mark.django_db
def test_roommate_preferences_reject_self_and_cross_scope(api_client, base):
    student = make_student(base, "HOS-RM-006")
    api_client.force_authenticate(base["admin"])

    self_preference = api_client.post(
        "/api/v1/hostel/roommate-preferences/",
        {
            "student": str(student.id),
            "preferred_student": str(student.id),
            "preference_type": "prefer",
        },
        format="json",
    )
    assert self_preference.status_code == 400

    other_inst = Institution.objects.create(code="HOS4", name="Other Hostel Inst 4")
    other_campus = Campus.objects.create(institution=other_inst, code="MAIN", name="Main")
    other_student = Student.objects.create(
        institution=other_inst,
        campus=other_campus,
        admission_number="HOS-OTH-RM",
        first_name="Other",
        last_name="Student",
        date_of_birth=date(2010, 1, 1),
        gender=Student.Gender.MALE,
        status=Student.LifecycleStatus.ACTIVE,
        admission_date=timezone.localdate(),
    )
    cross_scope = api_client.post(
        "/api/v1/hostel/roommate-preferences/",
        {
            "student": str(student.id),
            "preferred_student": str(other_student.id),
            "preference_type": "prefer",
        },
        format="json",
    )
    assert cross_scope.status_code in {400, 403, 404}

    api_client.force_authenticate(base["parent"])
    parent = api_client.get(
        "/api/v1/hostel/roommate-preferences/suggest/",
        {"student": str(student.id)},
        format="json",
    )
    assert parent.status_code in {403, 404}
    assert not HostelRoommatePreference.objects.exists()
