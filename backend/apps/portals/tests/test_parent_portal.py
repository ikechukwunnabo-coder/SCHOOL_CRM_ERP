from datetime import date
from decimal import Decimal

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from apps.academics import services as academic_services
from apps.academics.tests.m3_helpers import make_school, make_structure, make_student, make_user
from apps.attendance.models import AttendanceRecord, AttendanceSession
from apps.finance.models import Invoice
from apps.guardians.models import Guardian
from apps.permissions.roles import PARENT_GUARDIAN, SUBJECT_TEACHER
from apps.students.models import StudentGuardian


def make_parent(institution, campus, code):
    user = make_user(code, institution, campus, role=PARENT_GUARDIAN)
    guardian = Guardian.objects.create(
        institution=institution,
        user=user,
        first_name="Ada",
        last_name="Parent",
        phone="08000000000",
        email=f"{code}@example.com",
    )
    return user, guardian


def link_child(guardian, student, *, portal_access=True):
    return StudentGuardian.objects.create(
        student=student,
        guardian=guardian,
        relationship="Mother",
        is_primary=True,
        financial_responsibility=True,
        portal_access=portal_access,
    )


@pytest.mark.django_db
def test_parent_portal_lists_only_linked_portal_access_children():
    institution, campuses = make_school("parentportal", ("main", "north"))
    parent, guardian = make_parent(institution, campuses[0], "pp-parent")
    linked = make_student(institution, campuses[0], "linked")
    hidden = make_student(institution, campuses[0], "hidden")
    other_campus = make_student(institution, campuses[1], "other")
    link_child(guardian, linked)
    link_child(guardian, hidden, portal_access=False)
    link_child(guardian, other_campus)
    client = APIClient()
    client.force_authenticate(parent)

    response = client.get("/api/v1/portal/parent/")

    assert response.status_code == status.HTTP_200_OK
    assert response.data["guardian"]["id"] == guardian.id
    assert [child["student"]["id"] for child in response.data["children"]] == [linked.id]


@pytest.mark.django_db
def test_parent_portal_child_detail_includes_enrolment_attendance_and_invoices():
    institution, campuses = make_school("parentdetail", ("main",))
    admin = make_user("pd-admin", institution, campuses[0])
    parent, guardian = make_parent(institution, campuses[0], "pd-parent")
    student = make_student(institution, campuses[0], "pd-child")
    link_child(guardian, student)
    structure = make_structure(admin, institution, campuses[0], "pd")
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=student,
    )
    attendance_session = AttendanceSession.objects.create(
        institution=institution,
        campus=campuses[0],
        session=structure["session"],
        term=structure["term"],
        class_level=structure["level"],
        arm=structure["arm"],
        offering=structure["offering"],
        attendance_date=date(2026, 2, 2),
        status=AttendanceSession.Status.CLOSED,
    )
    AttendanceRecord.objects.create(
        attendance_session=attendance_session,
        student=student,
        status=AttendanceRecord.Status.PRESENT,
    )
    absent_session = AttendanceSession.objects.create(
        institution=institution,
        campus=campuses[0],
        session=structure["session"],
        term=structure["term"],
        class_level=structure["level"],
        arm=structure["arm"],
        offering=structure["offering"],
        attendance_date=date(2026, 2, 3),
        status=AttendanceSession.Status.CLOSED,
    )
    AttendanceRecord.objects.create(
        attendance_session=absent_session,
        student=student,
        status=AttendanceRecord.Status.ABSENT,
    )
    issued = Invoice.objects.create(
        institution=institution,
        campus=campuses[0],
        student=student,
        session=structure["session"],
        term=structure["term"],
        invoice_number="PD-INV-1",
        total_amount=Decimal("500.00"),
        balance_amount=Decimal("500.00"),
        status=Invoice.Status.ISSUED,
    )
    Invoice.objects.create(
        institution=institution,
        campus=campuses[0],
        student=student,
        session=structure["session"],
        term=structure["term"],
        invoice_number="PD-INV-2",
        total_amount=Decimal("900.00"),
        balance_amount=Decimal("900.00"),
        status=Invoice.Status.DRAFT,
    )
    client = APIClient()
    client.force_authenticate(parent)

    response = client.get(f"/api/v1/portal/parent/children/{student.id}/")

    assert response.status_code == status.HTTP_200_OK
    assert response.data["student"]["id"] == student.id
    assert response.data["current_enrolment"]["class_level"]["id"] == structure["level"].id
    assert response.data["attendance"]["summary"] == {
        "present": 1,
        "absent": 1,
        "late": 0,
        "excused": 0,
        "total": 2,
    }
    assert response.data["attendance"]["recent"][0]["subject"] == "Mathematics"
    assert [invoice["id"] for invoice in response.data["invoices"]] == [issued.id]
    assert response.data["outstanding_balance"] == "500.00"


@pytest.mark.django_db
def test_parent_portal_denies_non_parent_role():
    institution, campuses = make_school("parentdeny", ("main",))
    teacher = make_user("parentdeny-teacher", institution, campuses[0], role=SUBJECT_TEACHER)
    client = APIClient()
    client.force_authenticate(teacher)

    response = client.get("/api/v1/portal/parent/")

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_parent_portal_denies_cross_campus_and_portal_access_false_children():
    institution, campuses = make_school("parentscope", ("main", "north"))
    parent, guardian = make_parent(institution, campuses[0], "scope-parent")
    cross_campus = make_student(institution, campuses[1], "scope-other")
    no_access = make_student(institution, campuses[0], "scope-hidden")
    link_child(guardian, cross_campus)
    link_child(guardian, no_access, portal_access=False)
    client = APIClient()
    client.force_authenticate(parent)

    cross_response = client.get(
        f"/api/v1/portal/parent/children/{cross_campus.id}/"
    )
    hidden_response = client.get(f"/api/v1/portal/parent/children/{no_access.id}/")

    assert cross_response.status_code == status.HTTP_404_NOT_FOUND
    assert hidden_response.status_code == status.HTTP_404_NOT_FOUND
