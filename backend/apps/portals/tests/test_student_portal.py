from datetime import date

import pytest
from django.core.files.base import ContentFile
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.academics import services as academic_services
from apps.academics.tests.m3_helpers import (
    make_employee,
    make_school,
    make_structure,
    make_student,
    make_user,
)
from apps.attendance.models import AttendanceRecord, AttendanceSession
from apps.examinations.models import AssessmentScheme, GradingScale, ReportCard, ResultRecord
from apps.permissions.roles import STUDENT, SUBJECT_TEACHER
from apps.teaching import services as teaching_services
from apps.teaching.models import TeacherAssignment


def make_student_user(institution, campus, code):
    user = make_user(code, institution, campus, role=STUDENT)
    student = make_student(institution, campus, code)
    student.user = user
    student.save(update_fields=["user"])
    return user, student


def make_exam_records(institution, campus, structure, student, prefix):
    scheme = AssessmentScheme.objects.create(
        institution=institution,
        campus=campus,
        session=structure["session"],
        term=structure["term"],
        class_level=structure["level"],
        arm=structure["arm"],
        name=f"{prefix} Scheme",
        code=f"{prefix}-SCH",
        effective_from=date(2026, 1, 1),
    )
    scale = GradingScale.objects.create(
        institution=institution,
        campus=campus,
        name=f"{prefix} Scale",
        code=f"{prefix}-SCALE",
        effective_from=date(2026, 1, 1),
        pass_mark=50,
        grades=[],
    )
    return scheme, scale


def make_result(
    institution,
    campus,
    structure,
    student,
    *,
    scheme,
    scale,
    result_status,
    score="86.00",
    grade="A",
):
    return ResultRecord.objects.create(
        institution=institution,
        campus=campus,
        student=student,
        offering=structure["offering"],
        scheme=scheme,
        grading_scale=scale,
        session=structure["session"],
        term=structure["term"],
        total_score=score,
        grade=grade,
        remark="Excellent",
        status=result_status,
        published_at=timezone.now(),
    )


@pytest.mark.django_db
def test_student_portal_returns_self_scoped_academic_data():
    institution, campuses = make_school("studentportal", ("main",))
    admin = make_user("sp-admin", institution, campuses[0])
    student_user, student = make_student_user(institution, campuses[0], "sp-self")
    structure = make_structure(admin, institution, campuses[0], "sp")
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
    employee = make_employee(institution, campuses[0], "SP-TEACHER", user=admin)
    teaching_services.assign_teacher(
        admin,
        offering=structure["offering"],
        employee=employee,
        role=TeacherAssignment.Role.LEAD,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    timetable = teaching_services.create_timetable(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        name="Published Timetable",
    )
    teaching_services.add_slot(
        admin,
        timetable=timetable,
        day_of_week=1,
        period=1,
        offering=structure["offering"],
        employee=employee,
        room="Room A",
    )
    teaching_services.approve_timetable(admin, timetable)
    teaching_services.publish_timetable(admin, timetable)
    client = APIClient()
    client.force_authenticate(student_user)

    response = client.get("/api/v1/portal/student/")

    assert response.status_code == status.HTTP_200_OK
    assert response.data["student"]["id"] == student.id
    assert response.data["academic_history"][0]["session"]["id"] == structure["session"].id
    assert response.data["current_enrolment"]["class_level"]["id"] == structure["level"].id
    assert response.data["subjects"][0]["subject"]["code"] == structure["subject"].code
    assert response.data["timetable"]["status"] == "published"
    assert response.data["timetable"]["slots"][0]["subject"]["id"] == structure["subject"].id
    assert response.data["timetable"]["slots"][0]["teacher"] == (
        f"{employee.first_name} {employee.last_name}"
    )
    assert response.data["attendance"]["summary"] == {
        "present": 1,
        "absent": 0,
        "late": 0,
        "excused": 0,
        "total": 1,
    }
    assert response.data["attendance"]["recent"][0]["subject"] == "Mathematics"


@pytest.mark.django_db
def test_student_portal_exposes_only_published_results_and_own_report_cards():
    institution, campuses = make_school("studentresults", ("main",))
    admin = make_user("sr-admin", institution, campuses[0])
    student_user, student = make_student_user(institution, campuses[0], "sr-self")
    _, other_student = make_student_user(institution, campuses[0], "sr-other")
    structure = make_structure(admin, institution, campuses[0], "sr")
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=student,
    )
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=other_student,
    )
    scheme, scale = make_exam_records(institution, campuses[0], structure, student, "SR")
    published = make_result(
        institution,
        campuses[0],
        structure,
        student,
        scheme=scheme,
        scale=scale,
        result_status=ResultRecord.Status.PUBLISHED,
    )
    draft_scheme, _ = make_exam_records(
        institution, campuses[0], structure, student, "SR-DRAFT"
    )
    make_result(
        institution,
        campuses[0],
        structure,
        student,
        scheme=draft_scheme,
        scale=scale,
        result_status=ResultRecord.Status.SUBMITTED,
        score="40.00",
        grade="F",
    )
    own_card = ReportCard.objects.create(
        institution=institution,
        campus=campuses[0],
        student=student,
        session=structure["session"],
        term=structure["term"],
        reference="RC-SR-SELF",
    )
    own_card.file.save("own-card.pdf", ContentFile(b"%PDF-1.4\n"), save=True)
    other_card = ReportCard.objects.create(
        institution=institution,
        campus=campuses[0],
        student=other_student,
        session=structure["session"],
        term=structure["term"],
        reference="RC-SR-OTHER",
    )
    other_card.file.save("other-card.pdf", ContentFile(b"%PDF-1.4\n"), save=True)
    client = APIClient()
    client.force_authenticate(student_user)

    response = client.get("/api/v1/portal/student/")

    assert response.status_code == status.HTTP_200_OK
    assert [result["id"] for result in response.data["results"]] == [published.id]
    assert [card["id"] for card in response.data["report_cards"]] == [own_card.id]
    assert response.data["report_cards"][0]["download_path"].endswith(
        f"/portal/student/report-cards/{own_card.id}/download/"
    )

    download = client.get(
        f"/api/v1/portal/student/report-cards/{own_card.id}/download/"
    )
    assert download.status_code == status.HTTP_200_OK
    assert download["Content-Type"] == "application/pdf"
    assert b"".join(download.streaming_content).startswith(b"%PDF")

    cross = client.get(f"/api/v1/portal/student/report-cards/{other_card.id}/download/")
    assert cross.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_student_portal_denies_unlinked_profile_and_cross_campus():
    institution, campuses = make_school("studentdeny", ("main", "north"))
    campus_user = make_user("sd-campus", institution, campuses[1], role=STUDENT)
    other_campus = make_student(institution, campuses[0], "sd-other")
    other_campus.user = campus_user
    other_campus.save(update_fields=["user"])
    unlinked_user = make_user("sd-unlinked", institution, campuses[0], role=STUDENT)
    teacher = make_user("sd-teacher", institution, campuses[0], role=SUBJECT_TEACHER)
    client = APIClient()

    client.force_authenticate(unlinked_user)
    assert client.get("/api/v1/portal/student/").status_code == status.HTTP_404_NOT_FOUND

    client.force_authenticate(campus_user)
    assert client.get("/api/v1/portal/student/").status_code == status.HTTP_404_NOT_FOUND

    client.force_authenticate(teacher)
    assert client.get("/api/v1/portal/student/").status_code == status.HTTP_403_FORBIDDEN
