from datetime import timedelta

import pytest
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
from apps.attendance.models import (
    AttendanceRecord,
    AttendanceSession,
    TeacherAttendanceRecord,
)
from apps.lms.models import (
    Announcement,
    Assignment,
    AssignmentSubmission,
    Classroom,
    DiscussionPost,
    DiscussionThread,
    LearningMaterial,
    Quiz,
    QuizAttempt,
)
from apps.permissions.models import Role, UserRole
from apps.permissions.roles import PARENT_GUARDIAN, SUBJECT_TEACHER
from apps.teaching import services as teaching_services
from apps.teaching.models import TeacherAssignment


@pytest.mark.django_db
def test_teacher_portal_returns_assignments_for_teacher_user():
    institution, campuses = make_school("teachportal", ("main",))
    admin = make_user("tp-admin", institution, campuses[0])
    teacher_user = make_user("tp-teacher", institution, campuses[0])
    Role.objects.get_or_create(name=SUBJECT_TEACHER, defaults={"is_system": True})
    UserRole.objects.create(user=teacher_user, role=Role.objects.get(name=SUBJECT_TEACHER))
    employee = make_employee(institution, campuses[0], "TP-1")
    employee.user = teacher_user
    employee.save(update_fields=["user"])
    structure = make_structure(admin, institution, campuses[0], "tp")
    today = timezone.localdate()
    teaching_services.assign_teacher(
        admin,
        offering=structure["offering"],
        employee=employee,
        role=TeacherAssignment.Role.LEAD,
        start_date=today - timedelta(days=1),
        end_date=today + timedelta(days=30),
        workload_hours=5,
    )
    client = APIClient()
    client.force_authenticate(user=teacher_user)
    response = client.get("/api/v1/portal/")
    assert response.status_code == status.HTTP_200_OK
    assert response.data["teacher"]["assignment_count"] == 1
    assert len(response.data["assignments"]) == 1


@pytest.mark.django_db
def test_teacher_portal_exposes_scoped_students_timetable_attendance_and_materials():
    institution, campuses = make_school("teachportaldetail", ("main",))
    admin = make_user("tpd-admin", institution, campuses[0])
    teacher_user = make_user("tpd-teacher", institution, campuses[0])
    teacher_role, _ = Role.objects.get_or_create(
        name=SUBJECT_TEACHER, defaults={"is_system": True}
    )
    UserRole.objects.get_or_create(user=teacher_user, role=teacher_role)
    employee = make_employee(institution, campuses[0], "TPD-1", user=teacher_user)
    structure = make_structure(admin, institution, campuses[0], "tpd")
    student = make_student(institution, campuses[0], "TPD-S1")
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=student,
    )
    today = timezone.localdate()
    teaching_services.assign_teacher(
        admin,
        offering=structure["offering"],
        employee=employee,
        role=TeacherAssignment.Role.LEAD,
        start_date=today - timedelta(days=1),
        end_date=today + timedelta(days=30),
        workload_hours=5,
    )
    timetable = teaching_services.create_timetable(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        name="TPD timetable",
    )
    teaching_services.add_slot(
        admin,
        timetable=timetable,
        day_of_week=2,
        period=3,
        offering=structure["offering"],
        employee=employee,
        room="Room 4",
    )
    teaching_services.approve_timetable(admin, timetable)
    teaching_services.publish_timetable(admin, timetable)
    attendance_session = AttendanceSession.objects.create(
        institution=institution,
        campus=campuses[0],
        session=structure["session"],
        term=structure["term"],
        class_level=structure["level"],
        arm=structure["arm"],
        offering=structure["offering"],
        attendance_date=today,
        status=AttendanceSession.Status.CLOSED,
    )
    AttendanceRecord.objects.create(
        attendance_session=attendance_session,
        student=student,
        status=AttendanceRecord.Status.PRESENT,
    )
    TeacherAttendanceRecord.objects.create(
        institution=institution,
        campus=campuses[0],
        employee=employee,
        attendance_date=today,
        status=AttendanceRecord.Status.PRESENT,
        approval_status=TeacherAttendanceRecord.ApprovalStatus.APPROVED,
    )
    TeacherAttendanceRecord.objects.create(
        institution=institution,
        campus=campuses[0],
        employee=employee,
        attendance_date=today - timedelta(days=1),
        status=AttendanceRecord.Status.PRESENT,
        approval_status=TeacherAttendanceRecord.ApprovalStatus.DRAFT,
    )
    classroom = Classroom.objects.create(
        institution=institution,
        campus=campuses[0],
        offering=structure["offering"],
        title="TPD classroom",
        status=Classroom.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    LearningMaterial.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=classroom,
        title="Published handout",
        material_type=LearningMaterial.MaterialType.NOTE,
        content="Read this.",
        status=LearningMaterial.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    LearningMaterial.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=classroom,
        title="Draft handout",
        material_type=LearningMaterial.MaterialType.NOTE,
        content="Not ready.",
    )
    other = make_structure(admin, institution, campuses[0], "tpd-other")
    other_classroom = Classroom.objects.create(
        institution=institution,
        campus=campuses[0],
        offering=other["offering"],
        title="Other classroom",
        status=Classroom.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    LearningMaterial.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=other_classroom,
        title="Other subject handout",
        material_type=LearningMaterial.MaterialType.NOTE,
        content="Unassigned.",
        status=LearningMaterial.Status.PUBLISHED,
        published_at=timezone.now(),
    )

    client = APIClient()
    client.force_authenticate(user=teacher_user)
    response = client.get("/api/v1/portal/")

    assert response.status_code == status.HTTP_200_OK
    data = response.data
    assert data["teacher"]["full_name"] == "Ada Obi"
    assert data["teacher"]["workload_hours"] == 5
    assert len(data["assignments"]) == 1
    assignment = data["assignments"][0]
    assert assignment["subject"]["name"] == "Mathematics"
    assert assignment["student_count"] == 1
    assert assignment["published_material_count"] == 1
    assert [row["admission_number"] for row in data["students"]] == ["ADM-TPD-S1"]
    assert data["students"][0]["offering_ids"] == [structure["offering"].id]
    assert len(data["timetable_slots"]) == 1
    assert data["timetable_slots"][0]["room"] == "Room 4"
    assert data["attendance"]["summary"]["present"] == 1
    assert data["attendance"]["summary"]["total"] == 1
    assert data["attendance"]["recent_sessions"][0]["attendance"]["present"] == 1
    assert data["attendance"]["teacher_summary"]["statuses"]["present"] == 2
    assert data["attendance"]["teacher_summary"]["statuses"]["total"] == 2
    assert data["attendance"]["teacher_summary"]["approval"]["approved"] == 1
    assert data["attendance"]["teacher_summary"]["approval"]["draft"] == 1
    assert [row["title"] for row in data["materials"]] == ["Published handout"]


@pytest.mark.django_db
def test_teacher_portal_exposes_scoped_lms_activity():
    institution, campuses = make_school("teachportallms", ("main",))
    admin = make_user("tpl-admin", institution, campuses[0])
    teacher_user = make_user("tpl-teacher", institution, campuses[0])
    teacher_role, _ = Role.objects.get_or_create(
        name=SUBJECT_TEACHER, defaults={"is_system": True}
    )
    UserRole.objects.get_or_create(user=teacher_user, role=teacher_role)
    employee = make_employee(institution, campuses[0], "TPL-1", user=teacher_user)
    structure = make_structure(admin, institution, campuses[0], "tpl")
    student = make_student(institution, campuses[0], "TPL-S1")
    today = timezone.localdate()
    teaching_services.assign_teacher(
        admin,
        offering=structure["offering"],
        employee=employee,
        role=TeacherAssignment.Role.LEAD,
        start_date=today - timedelta(days=1),
        end_date=today + timedelta(days=30),
        workload_hours=5,
    )
    classroom = Classroom.objects.create(
        institution=institution,
        campus=campuses[0],
        offering=structure["offering"],
        title="TPL classroom",
        status=Classroom.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    Announcement.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=classroom,
        title="Published notice",
        body="Live",
        status=Announcement.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    Announcement.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=classroom,
        title="Draft notice",
        body="Hidden",
    )
    assignment = Assignment.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=classroom,
        title="Published assignment",
        due_at=timezone.now() + timedelta(days=2),
        status=Assignment.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    Assignment.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=classroom,
        title="Draft assignment",
    )
    thread = DiscussionThread.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=classroom,
        title="Published discussion",
        body="Discuss",
        status=DiscussionThread.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    DiscussionThread.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=classroom,
        title="Draft discussion",
    )
    DiscussionPost.objects.create(
        institution=institution,
        campus=campuses[0],
        thread=thread,
        author=admin,
        body="First post",
    )
    AssignmentSubmission.objects.create(
        institution=institution,
        campus=campuses[0],
        assignment=assignment,
        student=student,
        text_response="Submitted",
    )
    other = make_structure(admin, institution, campuses[0], "tpl-other")
    other_student = make_student(institution, campuses[0], "TPL-S2")
    other_classroom = Classroom.objects.create(
        institution=institution,
        campus=campuses[0],
        offering=other["offering"],
        title="Other classroom",
        status=Classroom.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    other_assignment = Assignment.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=other_classroom,
        title="Unassigned assignment",
        status=Assignment.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    AssignmentSubmission.objects.create(
        institution=institution,
        campus=campuses[0],
        assignment=other_assignment,
        student=other_student,
        text_response="Not in scope",
    )
    other_quiz = Quiz.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=other_classroom,
        title="Unassigned quiz",
        status=Quiz.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    QuizAttempt.objects.create(
        institution=institution,
        campus=campuses[0],
        quiz=other_quiz,
        student=other_student,
        score=1,
        max_score=2,
    )
    quiz = Quiz.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=classroom,
        title="Open quiz",
        status=Quiz.Status.PUBLISHED,
        available_from=timezone.now() - timedelta(hours=1),
        available_until=timezone.now() + timedelta(hours=1),
        published_at=timezone.now(),
    )
    Quiz.objects.create(
        institution=institution,
        campus=campuses[0],
        classroom=classroom,
        title="Draft quiz",
    )
    QuizAttempt.objects.create(
        institution=institution,
        campus=campuses[0],
        quiz=quiz,
        student=student,
        score=2,
        max_score=2,
    )

    client = APIClient()
    client.force_authenticate(user=teacher_user)
    response = client.get("/api/v1/portal/")

    assert response.status_code == status.HTTP_200_OK
    data = response.data
    assert [row["title"] for row in data["announcements"]] == ["Published notice"]
    assert [row["title"] for row in data["lms_assignments"]] == [
        "Published assignment"
    ]
    assert data["lms_assignments"][0]["submission_count"] == 1
    assert len(data["submissions"]) == 1
    submission = data["submissions"][0]
    assert submission["assignment"]["title"] == "Published assignment"
    assert submission["student"]["admission_number"] == "ADM-TPL-S1"
    assert submission["status"] == AssignmentSubmission.Status.SUBMITTED
    assert submission["is_late"] is False
    assert submission["has_file"] is False
    assert [row["title"] for row in data["discussions"]] == ["Published discussion"]
    assert data["discussions"][0]["post_count"] == 1
    assert [row["title"] for row in data["quizzes"]] == ["Open quiz"]
    assert data["quizzes"][0]["is_open"] is True
    assert data["quizzes"][0]["attempt_count"] == 1
    assert len(data["quiz_attempts"]) == 1
    attempt = data["quiz_attempts"][0]
    assert attempt["quiz"]["title"] == "Open quiz"
    assert attempt["student"]["admission_number"] == "ADM-TPL-S1"
    assert attempt["score"] == 2
    assert attempt["max_score"] == 2


@pytest.mark.django_db
def test_teacher_portal_denies_parent_role():
    institution, campuses = make_school("teachportaldeny", ("main",))
    parent = make_user("tp-parent", institution, campuses[0])
    Role.objects.get_or_create(name=PARENT_GUARDIAN, defaults={"is_system": True})
    UserRole.objects.create(user=parent, role=Role.objects.get(name=PARENT_GUARDIAN))
    client = APIClient()
    client.force_authenticate(user=parent)
    response = client.get("/api/v1/portal/")
    assert response.status_code == status.HTTP_403_FORBIDDEN
