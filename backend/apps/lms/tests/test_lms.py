from datetime import date, timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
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
from apps.lms.models import (
    Announcement,
    Assignment,
    AssignmentSubmission,
    Classroom,
    LearningMaterial,
)
from apps.permissions.roles import STUDENT, SUBJECT_TEACHER
from apps.teaching import services as teaching_services
from apps.teaching.models import TeacherAssignment


def make_student_user(institution, campus, code):
    user = make_user(code, institution, campus, role=STUDENT)
    student = make_student(institution, campus, code)
    student.user = user
    student.save(update_fields=["user"])
    return user, student


def create_classroom(client, offering, title):
    return client.post(
        "/api/v1/lms/classrooms/",
        {"offering": str(offering.id), "title": title, "description": "Classroom"},
        format="json",
    )


def create_material(client, classroom, payload):
    data = {"classroom": str(classroom.id), **payload}
    return client.post("/api/v1/lms/materials/", data, format="json")


@pytest.mark.django_db
def test_teacher_manages_assigned_classroom_and_material_download():
    institution, campuses = make_school("lmsassigned", ("main",))
    admin = make_user("lms-a-admin", institution, campuses[0])
    structure = make_structure(admin, institution, campuses[0], "lms")
    teacher = make_user("lms-a-teacher", institution, campuses[0], role=SUBJECT_TEACHER)
    employee = make_employee(institution, campuses[0], "LMS-A", user=teacher)
    teaching_services.assign_teacher(
        admin,
        offering=structure["offering"],
        employee=employee,
        role=TeacherAssignment.Role.LEAD,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    client = APIClient()
    client.force_authenticate(teacher)

    classroom_response = create_classroom(
        client, structure["offering"], "Mathematics classroom"
    )
    assert classroom_response.status_code == status.HTTP_201_CREATED
    classroom = Classroom.objects.get(pk=classroom_response.data["id"])
    assert classroom.institution_id == institution.id
    assert classroom.campus_id == campuses[0].id
    assert classroom.status == Classroom.Status.DRAFT

    publish_classroom = client.post(
        f"/api/v1/lms/classrooms/{classroom.id}/publish/", {}, format="json"
    )
    assert publish_classroom.status_code == status.HTTP_200_OK
    assert publish_classroom.data["status"] == Classroom.Status.PUBLISHED

    upload = SimpleUploadedFile(
        "handout.pdf", b"%PDF-1.4\n", content_type="application/pdf"
    )
    file_response = client.post(
        "/api/v1/lms/materials/",
        {
            "classroom": str(classroom.id),
            "title": "Fractions handout",
            "description": "Week one",
            "material_type": LearningMaterial.MaterialType.FILE,
            "file": upload,
        },
        format="multipart",
    )
    assert file_response.status_code == status.HTTP_201_CREATED
    assert file_response.data["has_file"] is True
    material = LearningMaterial.objects.get(pk=file_response.data["id"])
    assert material.institution_id == institution.id
    assert material.campus_id == campuses[0].id

    publish_material = client.post(
        f"/api/v1/lms/materials/{material.id}/publish/", {}, format="json"
    )
    assert publish_material.status_code == status.HTTP_200_OK
    assert publish_material.data["status"] == LearningMaterial.Status.PUBLISHED

    download = client.get(f"/api/v1/lms/materials/{material.id}/download/")
    assert download.status_code == status.HTTP_200_OK
    assert b"".join(download.streaming_content).startswith(b"%PDF")

    thread_response = create_discussion(
        client, classroom, {"title": "Teacher thread", "body": "Discuss fractions"}
    )
    assert thread_response.status_code == status.HTTP_201_CREATED
    thread_id = thread_response.data["id"]
    draft_reply = client.post(
        f"/api/v1/lms/discussions/{thread_id}/reply/",
        {"body": "Too early"},
        format="json",
    )
    assert draft_reply.status_code == status.HTTP_400_BAD_REQUEST
    publish_thread = client.post(
        f"/api/v1/lms/discussions/{thread_id}/publish/", {}, format="json"
    )
    assert publish_thread.status_code == status.HTTP_200_OK
    assert publish_thread.data["status"] == "published"
    thread_posts = client.get(f"/api/v1/lms/discussions/{thread_id}/posts/")
    assert thread_posts.status_code == status.HTTP_200_OK
    assert thread_posts.data == []
    reply = client.post(
        f"/api/v1/lms/discussions/{thread_id}/reply/",
        {"body": "Teacher guidance"},
        format="json",
    )
    assert reply.status_code == status.HTTP_201_CREATED
    assert reply.data["body"] == "Teacher guidance"
    assert reply.data["student"] is None
    thread_posts = client.get(f"/api/v1/lms/discussions/{thread_id}/posts/")
    assert len(thread_posts.data) == 1
    assert thread_posts.data[0]["body"] == "Teacher guidance"
    assert thread_posts.data[0]["is_hidden"] is False
    post_id = thread_posts.data[0]["id"]
    moderate_path = f"/api/v1/lms/discussions/{thread_id}/posts/{post_id}/moderate/"
    hide = client.post(moderate_path, {"hidden": True}, format="json")
    assert hide.status_code == status.HTTP_200_OK
    assert hide.data["is_hidden"] is True
    assert hide.data["hidden_at"] is not None
    staff_posts = client.get(f"/api/v1/lms/discussions/{thread_id}/posts/")
    assert staff_posts.data[0]["is_hidden"] is True
    unhide = client.post(moderate_path, {"hidden": False}, format="json")
    assert unhide.status_code == status.HTTP_200_OK
    assert unhide.data["is_hidden"] is False
    assert unhide.data["hidden_at"] is None
    thread_detail = client.get(f"/api/v1/lms/discussions/{thread_id}/")
    assert thread_detail.data["post_count"] == 1
    lock_thread = client.post(
        f"/api/v1/lms/discussions/{thread_id}/lock/", {}, format="json"
    )
    assert lock_thread.status_code == status.HTTP_200_OK
    assert lock_thread.data["status"] == "locked"
    locked_reply = client.post(
        f"/api/v1/lms/discussions/{thread_id}/reply/",
        {"body": "After lock"},
        format="json",
    )
    assert locked_reply.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_lms_material_sources_and_external_url_are_validated():
    institution, campuses = make_school("lmsvalid", ("main",))
    admin = make_user("lms-v-admin", institution, campuses[0])
    structure = make_structure(admin, institution, campuses[0], "valid")
    client = APIClient()
    client.force_authenticate(admin)
    classroom = Classroom.objects.create(
        institution=institution,
        campus=campuses[0],
        offering=structure["offering"],
        title="Validated classroom",
    )
    base = {"title": "Resource", "material_type": LearningMaterial.MaterialType.LINK}

    missing_file = create_material(
        client,
        classroom,
        {"title": "Missing", "material_type": LearningMaterial.MaterialType.FILE},
    )
    assert missing_file.status_code == status.HTTP_400_BAD_REQUEST
    assert "file" in missing_file.data["errors"]

    insecure_link = create_material(
        client, classroom, {**base, "external_url": "http://example.com/resource"}
    )
    assert insecure_link.status_code == status.HTTP_400_BAD_REQUEST
    assert "external_url" in insecure_link.data["errors"]

    local_link = create_material(
        client, classroom, {**base, "external_url": "https://localhost/resource"}
    )
    assert local_link.status_code == status.HTTP_400_BAD_REQUEST

    empty_note = create_material(
        client,
        classroom,
        {"title": "Empty note", "material_type": LearningMaterial.MaterialType.NOTE},
    )
    assert empty_note.status_code == status.HTTP_400_BAD_REQUEST
    assert "content" in empty_note.data["errors"]

    bad_file = client.post(
        "/api/v1/lms/materials/",
        {
            "classroom": str(classroom.id),
            "title": "Executable",
            "material_type": LearningMaterial.MaterialType.FILE,
            "file": SimpleUploadedFile(
                "payload.exe", b"MZ", content_type="application/octet-stream"
            ),
        },
        format="multipart",
    )
    assert bad_file.status_code == status.HTTP_400_BAD_REQUEST
    assert "file" in bad_file.data["errors"]

    valid_note = create_material(
        client,
        classroom,
        {
            "title": "Reading note",
            "material_type": LearningMaterial.MaterialType.NOTE,
            "content": "Read chapter one before Friday.",
        },
    )
    assert valid_note.status_code == status.HTTP_201_CREATED
    assert valid_note.data["content"] == "Read chapter one before Friday."


@pytest.mark.django_db
def test_student_portal_exposes_only_published_materials_and_secure_download():
    institution, campuses = make_school("lmsstudent", ("main",))
    admin = make_user("lms-s-admin", institution, campuses[0])
    student_user, student = make_student_user(
        institution, campuses[0], "lms-s-student"
    )
    structure = make_structure(admin, institution, campuses[0], "visible")
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=student,
    )
    hidden_structure = make_structure(admin, institution, campuses[0], "hidden")
    client = APIClient()
    client.force_authenticate(admin)

    classroom_response = create_classroom(
        client, structure["offering"], "Visible classroom"
    )
    classroom = Classroom.objects.get(pk=classroom_response.data["id"])
    client.post(f"/api/v1/lms/classrooms/{classroom.id}/publish/", {}, format="json")

    link_response = create_material(
        client,
        classroom,
        {
            "title": "Useful link",
            "material_type": LearningMaterial.MaterialType.LINK,
            "external_url": "https://example.com/lesson",
        },
    )
    assert link_response.status_code == status.HTTP_201_CREATED
    client.post(
        f"/api/v1/lms/materials/{link_response.data['id']}/publish/",
        {},
        format="json",
    )

    file_response = client.post(
        "/api/v1/lms/materials/",
        {
            "classroom": str(classroom.id),
            "title": "Published handout",
            "material_type": LearningMaterial.MaterialType.FILE,
            "file": SimpleUploadedFile(
                "published.pdf", b"%PDF-1.4\n", content_type="application/pdf"
            ),
        },
        format="multipart",
    )
    assert file_response.status_code == status.HTTP_201_CREATED
    client.post(
        f"/api/v1/lms/materials/{file_response.data['id']}/publish/",
        {},
        format="json",
    )

    draft_response = create_material(
        client,
        classroom,
        {
            "title": "Draft note",
            "material_type": LearningMaterial.MaterialType.NOTE,
            "content": "Not ready",
        },
    )
    assert draft_response.status_code == status.HTTP_201_CREATED

    hidden_classroom_response = create_classroom(
        client, hidden_structure["offering"], "Hidden classroom"
    )
    hidden_classroom = Classroom.objects.get(pk=hidden_classroom_response.data["id"])
    client.post(
        f"/api/v1/lms/classrooms/{hidden_classroom.id}/publish/", {}, format="json"
    )
    hidden_response = create_material(
        client,
        hidden_classroom,
        {
            "title": "Hidden note",
            "material_type": LearningMaterial.MaterialType.NOTE,
            "content": "Other offering",
        },
    )
    client.post(
        f"/api/v1/lms/materials/{hidden_response.data['id']}/publish/",
        {},
        format="json",
    )

    client.force_authenticate(student_user)
    portal = client.get("/api/v1/portal/student/")

    assert portal.status_code == status.HTTP_200_OK
    material_ids = {str(item["id"]) for item in portal.data["materials"]}
    assert material_ids == {
        link_response.data["id"],
        file_response.data["id"],
    }
    file_item = next(
        item for item in portal.data["materials"] if item["material_type"] == "file"
    )
    assert file_item["download_path"].endswith(
        f"/portal/student/materials/{file_response.data['id']}/download/"
    )

    download = client.get(file_item["download_path"])
    assert download.status_code == status.HTTP_200_OK
    assert b"".join(download.streaming_content).startswith(b"%PDF")

    draft_download = client.get(
        f"/api/v1/portal/student/materials/{draft_response.data['id']}/download/"
    )
    assert draft_download.status_code == status.HTTP_404_NOT_FOUND

    hidden_download = client.get(
        f"/api/v1/portal/student/materials/{hidden_response.data['id']}/download/"
    )
    assert hidden_download.status_code == status.HTTP_404_NOT_FOUND

    staff_materials = client.get("/api/v1/lms/materials/")
    assert staff_materials.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_teacher_scope_limits_lms_classrooms_to_active_assignments():
    institution, campuses = make_school("lmsscope", ("main", "north"))
    admin_main = make_user("lms-scope-main", institution, campuses[0])
    admin_north = make_user("lms-scope-north", institution, campuses[1])
    main_structure = make_structure(admin_main, institution, campuses[0], "scope-main")
    north_structure = make_structure(admin_north, institution, campuses[1], "scope-north")
    denied_structure = make_structure(
        admin_north, institution, campuses[1], "scope-denied"
    )
    teacher = make_user(
        "lms-scope-teacher", institution, campuses[0], role=SUBJECT_TEACHER
    )
    employee = make_employee(institution, campuses[0], "LMS-SCOPE", user=teacher)
    teaching_services.assign_teacher(
        admin_main,
        offering=main_structure["offering"],
        employee=employee,
        role=TeacherAssignment.Role.LEAD,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    admin_client = APIClient()
    admin_client.force_authenticate(admin_main)
    main_classroom_response = create_classroom(
        admin_client, main_structure["offering"], "Assigned classroom"
    )
    assert main_classroom_response.status_code == status.HTTP_201_CREATED
    admin_north_client = APIClient()
    admin_north_client.force_authenticate(admin_north)
    north_classroom_response = create_classroom(
        admin_north_client, north_structure["offering"], "Other campus classroom"
    )
    assert north_classroom_response.status_code == status.HTTP_201_CREATED

    client = APIClient()
    client.force_authenticate(teacher)
    visible = client.get("/api/v1/lms/classrooms/")
    assert visible.status_code == status.HTTP_200_OK
    assert [row["id"] for row in visible.data["results"]] == [
        main_classroom_response.data["id"]
    ]

    denied = create_classroom(
        client, denied_structure["offering"], "Unauthorized classroom"
    )
    assert denied.status_code == status.HTTP_403_FORBIDDEN

    student_user = make_user("lms-scope-student", institution, campuses[0], role=STUDENT)
    client.force_authenticate(student_user)
    assert client.get("/api/v1/lms/classrooms/").status_code == status.HTTP_403_FORBIDDEN


def create_announcement(client, classroom, payload):
    data = {"classroom": str(classroom.id), **payload}
    return client.post("/api/v1/lms/announcements/", data, format="json")


@pytest.mark.django_db
def test_announcement_visibility_and_publish():
    institution, campuses = make_school("lmsannounce", ("main",))
    admin = make_user("lms-an-admin", institution, campuses[0])
    student_user, student = make_student_user(
        institution, campuses[0], "lms-an-student"
    )
    structure = make_structure(admin, institution, campuses[0], "announce")
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=student,
    )
    hidden_structure = make_structure(admin, institution, campuses[0], "ann-hidden")

    admin_client = APIClient()
    admin_client.force_authenticate(admin)
    classroom_response = create_classroom(
        admin_client, structure["offering"], "Announcement classroom"
    )
    classroom = Classroom.objects.get(pk=classroom_response.data["id"])
    admin_client.post(
        f"/api/v1/lms/classrooms/{classroom.id}/publish/", {}, format="json"
    )
    hidden_classroom_response = create_classroom(
        admin_client, hidden_structure["offering"], "Hidden announcement classroom"
    )
    hidden_classroom = Classroom.objects.get(
        pk=hidden_classroom_response.data["id"]
    )
    admin_client.post(
        f"/api/v1/lms/classrooms/{hidden_classroom.id}/publish/", {}, format="json"
    )

    draft_response = create_announcement(
        admin_client,
        classroom,
        {"title": "Draft notice", "body": "Not ready for students."},
    )
    assert draft_response.status_code == status.HTTP_201_CREATED
    draft = Announcement.objects.get(pk=draft_response.data["id"])
    assert draft.status == Announcement.Status.DRAFT

    hidden_response = create_announcement(
        admin_client,
        hidden_classroom,
        {"title": "Hidden notice", "body": "Other class only."},
    )
    admin_client.post(
        f"/api/v1/lms/announcements/{hidden_response.data['id']}/publish/",
        {},
        format="json",
    )
    published_response = create_announcement(
        admin_client,
        classroom,
        {"title": "Published notice", "body": "Bring your textbooks tomorrow."},
    )
    publish = admin_client.post(
        f"/api/v1/lms/announcements/{published_response.data['id']}/publish/",
        {},
        format="json",
    )
    assert publish.status_code == status.HTTP_200_OK
    assert publish.data["status"] == Announcement.Status.PUBLISHED

    student_client = APIClient()
    student_client.force_authenticate(student_user)
    portal = student_client.get("/api/v1/portal/student/")
    assert portal.status_code == status.HTTP_200_OK
    announcement_ids = {
        str(item["id"]) for item in portal.data["announcements"]
    }
    assert announcement_ids == {published_response.data["id"]}
    notice = portal.data["announcements"][0]
    assert notice["title"] == "Published notice"
    assert notice["body"] == "Bring your textbooks tomorrow."
    assert notice["subject"]["name"] == structure["subject"].name
    assert notice["classroom"]["title"] == "Announcement classroom"
    assert (
        student_client.get("/api/v1/lms/announcements/").status_code
        == status.HTTP_403_FORBIDDEN
    )


def create_assignment(client, classroom, payload):
    data = {"classroom": str(classroom.id), **payload}
    return client.post("/api/v1/lms/assignments/", data, format="json")


@pytest.mark.django_db
def test_teacher_publishes_assignment_and_reviews_submission():
    institution, campuses = make_school("lmsassign", ("main",))
    admin = make_user("lms-as-admin", institution, campuses[0])
    student_user, student = make_student_user(
        institution, campuses[0], "lms-as-student"
    )
    structure = make_structure(admin, institution, campuses[0], "assign")
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=student,
    )
    teacher = make_user("lms-as-teacher", institution, campuses[0], role=SUBJECT_TEACHER)
    employee = make_employee(institution, campuses[0], "LMS-AS", user=teacher)
    teaching_services.assign_teacher(
        admin,
        offering=structure["offering"],
        employee=employee,
        role=TeacherAssignment.Role.LEAD,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )

    admin_client = APIClient()
    admin_client.force_authenticate(admin)
    classroom_response = create_classroom(
        admin_client, structure["offering"], "Assignment classroom"
    )
    classroom = Classroom.objects.get(pk=classroom_response.data["id"])
    admin_client.post(
        f"/api/v1/lms/classrooms/{classroom.id}/publish/", {}, format="json"
    )

    assignment_response = create_assignment(
        admin_client,
        classroom,
        {
            "title": "Fractions worksheet",
            "description": "Complete all questions",
            "instructions": "Show your workings.",
            "due_at": "2026-12-20T12:00:00Z",
            "max_score": 20,
        },
    )
    assert assignment_response.status_code == status.HTTP_201_CREATED
    assignment = Assignment.objects.get(pk=assignment_response.data["id"])
    assert assignment.status == Assignment.Status.DRAFT

    publish = admin_client.post(
        f"/api/v1/lms/assignments/{assignment.id}/publish/", {}, format="json"
    )
    assert publish.status_code == status.HTTP_200_OK
    assert publish.data["status"] == Assignment.Status.PUBLISHED

    student_client = APIClient()
    student_client.force_authenticate(student_user)
    portal = student_client.get("/api/v1/portal/student/")
    assert portal.status_code == status.HTTP_200_OK
    assert [str(item["id"]) for item in portal.data["assignments"]] == [
        assignment_response.data["id"]
    ]

    submit = student_client.post(
        f"/api/v1/portal/student/assignments/{assignment.id}/submit/",
        {"text_response": "My answers are attached."},
        format="json",
    )
    assert submit.status_code == status.HTTP_201_CREATED
    assert submit.data["status"] == AssignmentSubmission.Status.SUBMITTED

    teacher_client = APIClient()
    teacher_client.force_authenticate(teacher)
    submissions = teacher_client.get(
        f"/api/v1/lms/submissions/?assignment={assignment.id}"
    )
    assert submissions.status_code == status.HTTP_200_OK
    assert len(submissions.data["results"]) == 1
    submission_id = submissions.data["results"][0]["id"]

    review = teacher_client.post(
        f"/api/v1/lms/submissions/{submission_id}/review/",
        {
            "status": AssignmentSubmission.Status.GRADED,
            "score": "18.00",
            "teacher_comment": "Well done.",
        },
        format="json",
    )
    assert review.status_code == status.HTTP_200_OK
    assert review.data["status"] == AssignmentSubmission.Status.GRADED
    assert review.data["score"] == "18.00"

    portal = student_client.get("/api/v1/portal/student/")
    item = next(
        row
        for row in portal.data["assignments"]
        if str(row["id"]) == assignment_response.data["id"]
    )
    assert item["submission"]["status"] == AssignmentSubmission.Status.GRADED
    assert item["submission"]["score"] == "18.00"
    assert item["submission"]["teacher_comment"] == "Well done."


@pytest.mark.django_db
def test_assignment_visibility_submission_guards_and_file_download():
    institution, campuses = make_school("lmsaguard", ("main",))
    admin = make_user("lms-ag-admin", institution, campuses[0])
    student_user, student = make_student_user(
        institution, campuses[0], "lms-ag-student"
    )
    other_user, other_student = make_student_user(
        institution, campuses[0], "lms-ag-other"
    )
    structure = make_structure(admin, institution, campuses[0], "guard")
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
    hidden_structure = make_structure(admin, institution, campuses[0], "guard-hidden")

    admin_client = APIClient()
    admin_client.force_authenticate(admin)
    classroom_response = create_classroom(
        admin_client, structure["offering"], "Guard classroom"
    )
    classroom = Classroom.objects.get(pk=classroom_response.data["id"])
    admin_client.post(
        f"/api/v1/lms/classrooms/{classroom.id}/publish/", {}, format="json"
    )
    hidden_classroom_response = create_classroom(
        admin_client, hidden_structure["offering"], "Hidden classroom"
    )
    hidden_classroom = Classroom.objects.get(pk=hidden_classroom_response.data["id"])
    admin_client.post(
        f"/api/v1/lms/classrooms/{hidden_classroom.id}/publish/", {}, format="json"
    )

    draft_response = create_assignment(
        admin_client,
        classroom,
        {"title": "Draft assignment", "max_score": 10},
    )
    hidden_response = create_assignment(
        admin_client,
        hidden_classroom,
        {"title": "Hidden assignment", "max_score": 10},
    )
    admin_client.post(
        f"/api/v1/lms/assignments/{hidden_response.data['id']}/publish/",
        {},
        format="json",
    )
    published_response = create_assignment(
        admin_client,
        classroom,
        {"title": "Published assignment", "max_score": 10},
    )
    admin_client.post(
        f"/api/v1/lms/assignments/{published_response.data['id']}/publish/",
        {},
        format="json",
    )

    student_client = APIClient()
    student_client.force_authenticate(student_user)
    portal = student_client.get("/api/v1/portal/student/")
    assignment_ids = {str(item["id"]) for item in portal.data["assignments"]}
    assert assignment_ids == {published_response.data["id"]}

    draft_submit = student_client.post(
        f"/api/v1/portal/student/assignments/{draft_response.data['id']}/submit/",
        {"text_response": "Too early"},
        format="json",
    )
    assert draft_submit.status_code == status.HTTP_404_NOT_FOUND
    hidden_submit = student_client.post(
        f"/api/v1/portal/student/assignments/{hidden_response.data['id']}/submit/",
        {"text_response": "Not my class"},
        format="json",
    )
    assert hidden_submit.status_code == status.HTTP_404_NOT_FOUND

    empty_submit = student_client.post(
        f"/api/v1/portal/student/assignments/{published_response.data['id']}/submit/",
        {},
        format="json",
    )
    assert empty_submit.status_code == status.HTTP_400_BAD_REQUEST

    upload = SimpleUploadedFile(
        "answers.pdf", b"%PDF-1.4\n", content_type="application/pdf"
    )
    file_submit = student_client.post(
        f"/api/v1/portal/student/assignments/{published_response.data['id']}/submit/",
        {"file": upload},
        format="multipart",
    )
    assert file_submit.status_code == status.HTTP_201_CREATED
    submission_id = file_submit.data["id"]
    assert file_submit.data["has_file"] is True

    download = student_client.get(
        f"/api/v1/portal/student/submissions/{submission_id}/download/"
    )
    assert download.status_code == status.HTTP_200_OK
    assert b"".join(download.streaming_content).startswith(b"%PDF")

    other_client = APIClient()
    other_client.force_authenticate(other_user)
    assert (
        other_client.get(
            f"/api/v1/portal/student/submissions/{submission_id}/download/"
        ).status_code
        == status.HTTP_404_NOT_FOUND
    )
    assert (
        other_client.post(
            f"/api/v1/portal/student/assignments/{published_response.data['id']}/submit/",
            {"text_response": "Other student"},
            format="json",
        ).status_code
        == status.HTTP_201_CREATED
    )
    assert AssignmentSubmission.objects.filter(
        assignment_id=published_response.data["id"]
    ).count() == 2

    assert (
        student_client.get("/api/v1/lms/assignments/").status_code
        == status.HTTP_403_FORBIDDEN
    )

    teacher = make_user("lms-ag-teacher", institution, campuses[0], role=SUBJECT_TEACHER)
    make_employee(institution, campuses[0], "LMS-AG", user=teacher)
    teacher_client = APIClient()
    teacher_client.force_authenticate(teacher)
    assert teacher_client.get("/api/v1/lms/assignments/").status_code == status.HTTP_200_OK
    assert teacher_client.get("/api/v1/lms/assignments/").data["results"] == []


@pytest.mark.django_db
def test_teacher_assignment_scope_and_review_validation():
    institution, campuses = make_school("lmsascope", ("main",))
    admin = make_user("lms-ascope-admin", institution, campuses[0])
    student_user, student = make_student_user(
        institution, campuses[0], "lms-ascope-student"
    )
    structure = make_structure(admin, institution, campuses[0], "ascope")
    denied_structure = make_structure(admin, institution, campuses[0], "ascope-denied")
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=student,
    )
    teacher = make_user(
        "lms-ascope-teacher", institution, campuses[0], role=SUBJECT_TEACHER
    )
    employee = make_employee(institution, campuses[0], "LMS-ASCOPE", user=teacher)
    teaching_services.assign_teacher(
        admin,
        offering=structure["offering"],
        employee=employee,
        role=TeacherAssignment.Role.LEAD,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )

    admin_client = APIClient()
    admin_client.force_authenticate(admin)
    classroom_response = create_classroom(
        admin_client, structure["offering"], "Scoped assignment classroom"
    )
    classroom = Classroom.objects.get(pk=classroom_response.data["id"])
    admin_client.post(
        f"/api/v1/lms/classrooms/{classroom.id}/publish/", {}, format="json"
    )
    denied_classroom_response = create_classroom(
        admin_client, denied_structure["offering"], "Denied classroom"
    )
    denied_classroom = Classroom.objects.get(
        pk=denied_classroom_response.data["id"]
    )

    teacher_client = APIClient()
    teacher_client.force_authenticate(teacher)
    allowed = create_assignment(
        teacher_client,
        classroom,
        {"title": "Allowed assignment", "max_score": 10},
    )
    assert allowed.status_code == status.HTTP_201_CREATED
    denied = create_assignment(
        teacher_client,
        denied_classroom,
        {"title": "Denied assignment", "max_score": 10},
    )
    assert denied.status_code == status.HTTP_403_FORBIDDEN

    listed = teacher_client.get("/api/v1/lms/assignments/")
    assert listed.status_code == status.HTTP_200_OK
    assert [row["id"] for row in listed.data["results"]] == [allowed.data["id"]]

    teacher_client.post(
        f"/api/v1/lms/assignments/{allowed.data['id']}/publish/", {}, format="json"
    )
    student_client = APIClient()
    student_client.force_authenticate(student_user)
    submit = student_client.post(
        f"/api/v1/portal/student/assignments/{allowed.data['id']}/submit/",
        {"text_response": "Attempt"},
        format="json",
    )
    assert submit.status_code == status.HTTP_201_CREATED
    submission_id = submit.data["id"]

    too_high = teacher_client.post(
        f"/api/v1/lms/submissions/{submission_id}/review/",
        {"status": AssignmentSubmission.Status.GRADED, "score": "11.00"},
        format="json",
    )
    assert too_high.status_code == status.HTTP_400_BAD_REQUEST

    invalid_status = teacher_client.post(
        f"/api/v1/lms/submissions/{submission_id}/review/",
        {"status": AssignmentSubmission.Status.SUBMITTED},
        format="json",
    )
    assert invalid_status.status_code == status.HTTP_400_BAD_REQUEST

    returned = teacher_client.post(
        f"/api/v1/lms/submissions/{submission_id}/review/",
        {"status": AssignmentSubmission.Status.RETURNED, "teacher_comment": "Redo"},
        format="json",
    )
    assert returned.status_code == status.HTTP_200_OK
    assert returned.data["status"] == AssignmentSubmission.Status.RETURNED

    other_teacher = make_user(
        "lms-ascope-other", institution, campuses[0], role=SUBJECT_TEACHER
    )
    make_employee(institution, campuses[0], "LMS-ASCOPE-2", user=other_teacher)
    other_client = APIClient()
    other_client.force_authenticate(other_teacher)
    assert other_client.get("/api/v1/lms/assignments/").data["results"] == []
    assert (
        other_client.get(f"/api/v1/lms/submissions/{submission_id}/").status_code
        == status.HTTP_404_NOT_FOUND
    )

def create_discussion(client, classroom, payload):
    data = {"classroom": str(classroom.id), **payload}
    return client.post("/api/v1/lms/discussions/", data, format="json")


@pytest.mark.django_db
def test_discussion_visibility_posting_and_lock():
    institution, campuses = make_school("lmsdisc", ("main",))
    admin = make_user("lms-d-admin", institution, campuses[0])
    student_user, student = make_student_user(institution, campuses[0], "lms-d-student")
    structure = make_structure(admin, institution, campuses[0], "disc")
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=student,
    )
    hidden_structure = make_structure(admin, institution, campuses[0], "disc-hidden")

    admin_client = APIClient()
    admin_client.force_authenticate(admin)
    classroom_response = create_classroom(
        admin_client, structure["offering"], "Discussion classroom"
    )
    classroom = Classroom.objects.get(pk=classroom_response.data["id"])
    admin_client.post(
        f"/api/v1/lms/classrooms/{classroom.id}/publish/", {}, format="json"
    )
    hidden_classroom_response = create_classroom(
        admin_client, hidden_structure["offering"], "Hidden discussion classroom"
    )
    hidden_classroom = Classroom.objects.get(pk=hidden_classroom_response.data["id"])
    admin_client.post(
        f"/api/v1/lms/classrooms/{hidden_classroom.id}/publish/", {}, format="json"
    )

    draft_response = create_discussion(
        admin_client, classroom, {"title": "Draft thread", "body": "Not ready"}
    )
    assert draft_response.status_code == status.HTTP_201_CREATED
    hidden_response = create_discussion(
        admin_client, hidden_classroom, {"title": "Hidden thread", "body": "Other class"}
    )
    admin_client.post(
        f"/api/v1/lms/discussions/{hidden_response.data['id']}/publish/",
        {},
        format="json",
    )
    published_response = create_discussion(
        admin_client,
        classroom,
        {"title": "Published thread", "body": "Discuss chapter 1"},
    )
    publish = admin_client.post(
        f"/api/v1/lms/discussions/{published_response.data['id']}/publish/",
        {},
        format="json",
    )
    assert publish.status_code == status.HTTP_200_OK
    assert publish.data["status"] == "published"

    student_client = APIClient()
    student_client.force_authenticate(student_user)
    portal = student_client.get("/api/v1/portal/student/")
    assert portal.status_code == status.HTTP_200_OK
    assert [str(item["id"]) for item in portal.data["discussions"]] == [
        published_response.data["id"]
    ]
    thread = portal.data["discussions"][0]
    assert thread["title"] == "Published thread"
    assert thread["post_count"] == 0

    cannot_post_draft = student_client.post(
        f"/api/v1/portal/student/discussions/{draft_response.data['id']}/reply/",
        {"body": "Hello"},
        format="json",
    )
    assert cannot_post_draft.status_code == status.HTTP_404_NOT_FOUND
    cannot_post_hidden = student_client.post(
        f"/api/v1/portal/student/discussions/{hidden_response.data['id']}/reply/",
        {"body": "Hello"},
        format="json",
    )
    assert cannot_post_hidden.status_code == status.HTTP_404_NOT_FOUND

    reply = student_client.post(
        f"/api/v1/portal/student/discussions/{published_response.data['id']}/reply/",
        {"body": "My answer"},
        format="json",
    )
    assert reply.status_code == status.HTTP_201_CREATED
    assert reply.data["body"] == "My answer"
    assert str(reply.data["student"]["id"]) == str(student.id)

    posts = student_client.get(
        f"/api/v1/portal/student/discussions/{published_response.data['id']}/posts/"
    )
    assert posts.status_code == status.HTTP_200_OK
    assert len(posts.data) == 1
    assert posts.data[0]["body"] == "My answer"

    thread_id = published_response.data["id"]
    post_id = posts.data[0]["id"]
    moderate_path = f"/api/v1/lms/discussions/{thread_id}/posts/{post_id}/moderate/"
    denied_moderation = student_client.post(
        moderate_path,
        {"hidden": True},
        format="json",
    )
    assert denied_moderation.status_code == status.HTTP_403_FORBIDDEN
    hide = admin_client.post(moderate_path, {"hidden": True}, format="json")
    assert hide.status_code == status.HTTP_200_OK
    assert hide.data["is_hidden"] is True
    hidden_posts = student_client.get(
        f"/api/v1/portal/student/discussions/{thread_id}/posts/"
    )
    assert hidden_posts.status_code == status.HTTP_200_OK
    assert hidden_posts.data == []
    unhide = admin_client.post(moderate_path, {"hidden": False}, format="json")
    assert unhide.status_code == status.HTTP_200_OK
    visible_posts = student_client.get(
        f"/api/v1/portal/student/discussions/{thread_id}/posts/"
    )
    assert len(visible_posts.data) == 1
    assert visible_posts.data[0]["is_hidden"] is False

    portal = student_client.get("/api/v1/portal/student/")
    assert portal.data["discussions"][0]["post_count"] == 1

    lock = admin_client.post(
        f"/api/v1/lms/discussions/{published_response.data['id']}/lock/",
        {},
        format="json",
    )
    assert lock.status_code == status.HTTP_200_OK
    assert lock.data["status"] == "locked"
    locked_reply = student_client.post(
        f"/api/v1/portal/student/discussions/{published_response.data['id']}/reply/",
        {"body": "After lock"},
        format="json",
    )
    assert locked_reply.status_code == status.HTTP_400_BAD_REQUEST

    assert (
        student_client.get("/api/v1/lms/discussions/").status_code
        == status.HTTP_403_FORBIDDEN
    )


@pytest.mark.django_db
def test_quiz_authoring_submission_and_scoring():
    institution, campuses = make_school("lmsquiz", ("main",))
    admin = make_user("lms-q-admin", institution, campuses[0])
    student_user, student = make_student_user(institution, campuses[0], "lms-q-student")
    structure = make_structure(admin, institution, campuses[0], "quiz")
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=student,
    )

    admin_client = APIClient()
    admin_client.force_authenticate(admin)
    classroom_response = create_classroom(
        admin_client, structure["offering"], "Quiz classroom"
    )
    assert classroom_response.status_code == status.HTTP_201_CREATED
    classroom = Classroom.objects.get(pk=classroom_response.data["id"])
    admin_client.post(
        f"/api/v1/lms/classrooms/{classroom.id}/publish/", {}, format="json"
    )

    quiz_response = admin_client.post(
        "/api/v1/lms/quizzes/",
        {
            "classroom": str(classroom.id),
            "title": "Fractions quiz",
            "instructions": "Choose one answer per question.",
        },
        format="json",
    )
    assert quiz_response.status_code == status.HTTP_201_CREATED
    assert quiz_response.data["status"] == "draft"
    quiz_id = quiz_response.data["id"]

    empty_publish = admin_client.post(
        f"/api/v1/lms/quizzes/{quiz_id}/publish/", {}, format="json"
    )
    assert empty_publish.status_code == status.HTTP_400_BAD_REQUEST

    question_response = admin_client.post(
        "/api/v1/lms/quiz-questions/",
        {
            "quiz": quiz_id,
            "prompt": "What is 2 + 3?",
            "points": 2,
            "choices": [
                {"text": "4", "is_correct": False},
                {"text": "5", "is_correct": True},
            ],
        },
        format="json",
    )
    assert question_response.status_code == status.HTTP_201_CREATED
    assert len(question_response.data["choices"]) == 2
    correct_choice = next(
        choice
        for choice in question_response.data["choices"]
        if choice["is_correct"]
    )

    publish = admin_client.post(
        f"/api/v1/lms/quizzes/{quiz_id}/publish/", {}, format="json"
    )
    assert publish.status_code == status.HTTP_200_OK
    assert publish.data["status"] == "published"
    assert publish.data["max_score"] == 2

    student_client = APIClient()
    student_client.force_authenticate(student_user)
    portal = student_client.get("/api/v1/portal/student/")
    assert portal.status_code == status.HTTP_200_OK
    assert [str(item["id"]) for item in portal.data["quizzes"]] == [quiz_id]
    story_quiz = portal.data["quizzes"][0]
    assert story_quiz["question_count"] == 1
    assert story_quiz["attempt"] is None
    assert "is_correct" not in story_quiz["questions"][0]["choices"][0]

    incomplete = student_client.post(
        f"/api/v1/portal/student/quizzes/{quiz_id}/submit/",
        {"answers": []},
        format="json",
    )
    assert incomplete.status_code == status.HTTP_400_BAD_REQUEST

    submit = student_client.post(
        f"/api/v1/portal/student/quizzes/{quiz_id}/submit/",
        {
            "answers": [
                {
                    "question": str(question_response.data["id"]),
                    "choice": str(correct_choice["id"]),
                }
            ]
        },
        format="json",
    )
    assert submit.status_code == status.HTTP_201_CREATED
    assert submit.data["score"] == 2
    assert submit.data["max_score"] == 2
    assert submit.data["answers"][0]["is_correct"] is True

    duplicate = student_client.post(
        f"/api/v1/portal/student/quizzes/{quiz_id}/submit/",
        {
            "answers": [
                {
                    "question": str(question_response.data["id"]),
                    "choice": str(correct_choice["id"]),
                }
            ]
        },
        format="json",
    )
    assert duplicate.status_code == status.HTTP_400_BAD_REQUEST

    portal = student_client.get("/api/v1/portal/student/")
    assert portal.data["quizzes"][0]["attempt"]["score"] == 2
    assert (
        student_client.get("/api/v1/lms/quizzes/").status_code
        == status.HTTP_403_FORBIDDEN
    )

    attempts = admin_client.get("/api/v1/lms/quiz-attempts/")
    assert attempts.status_code == status.HTTP_200_OK
    assert attempts.data["results"][0]["score"] == 2
    assert str(attempts.data["results"][0]["student"]["id"]) == str(student.id)

    attempt_detail = admin_client.get(
        f"/api/v1/lms/quiz-attempts/{attempts.data['results'][0]['id']}/"
    )
    assert attempt_detail.status_code == status.HTTP_200_OK
    answer = attempt_detail.data["answers"][0]
    assert answer["question_prompt"] == "What is 2 + 3?"
    assert answer["selected_choice_text"] == "5"
    assert answer["is_correct"] is True

    attempt_id = attempts.data["results"][0]["id"]
    invalid_review = admin_client.post(
        f"/api/v1/lms/quiz-attempts/{attempt_id}/review/",
        {"score": 3},
        format="json",
    )
    assert invalid_review.status_code == status.HTTP_400_BAD_REQUEST
    review = admin_client.post(
        f"/api/v1/lms/quiz-attempts/{attempt_id}/review/",
        {"score": 1},
        format="json",
    )
    assert review.status_code == status.HTTP_200_OK
    assert review.data["score"] == 1
    denied_review = student_client.post(
        f"/api/v1/lms/quiz-attempts/{attempt_id}/review/",
        {"score": 2},
        format="json",
    )
    assert denied_review.status_code == status.HTTP_403_FORBIDDEN
    reviewed_detail = admin_client.get(
        f"/api/v1/lms/quiz-attempts/{attempt_id}/"
    )
    assert reviewed_detail.data["score"] == 1
    student_portal = student_client.get("/api/v1/portal/student/")
    assert student_portal.data["quizzes"][0]["attempt"]["score"] == 1

    close = admin_client.post(
        f"/api/v1/lms/quizzes/{quiz_id}/close/", {}, format="json"
    )
    assert close.status_code == status.HTTP_200_OK
    assert close.data["status"] == "closed"


@pytest.mark.django_db
def test_quiz_availability_window_controls_submission():
    institution, campuses = make_school("lmsquiz-window", ("main",))
    admin = make_user("lms-qw-admin", institution, campuses[0])
    student_user, student = make_student_user(
        institution, campuses[0], "lms-qw-student"
    )
    structure = make_structure(admin, institution, campuses[0], "quiz-window")
    academic_services.enrol_student(
        admin,
        session=structure["session"],
        class_level=structure["level"],
        arm=structure["arm"],
        student=student,
    )

    admin_client = APIClient()
    admin_client.force_authenticate(admin)
    classroom_response = create_classroom(
        admin_client, structure["offering"], "Window classroom"
    )
    classroom = Classroom.objects.get(pk=classroom_response.data["id"])
    admin_client.post(
        f"/api/v1/lms/classrooms/{classroom.id}/publish/", {}, format="json"
    )

    now = timezone.now()
    invalid_window = admin_client.post(
        "/api/v1/lms/quizzes/",
        {
            "classroom": str(classroom.id),
            "title": "Invalid quiz",
            "available_from": (now + timedelta(days=1)).isoformat(),
            "available_until": now.isoformat(),
        },
        format="json",
    )
    assert invalid_window.status_code == status.HTTP_400_BAD_REQUEST

    quiz_response = admin_client.post(
        "/api/v1/lms/quizzes/",
        {
            "classroom": str(classroom.id),
            "title": "Scheduled quiz",
            "available_from": (now + timedelta(days=1)).isoformat(),
            "available_until": (now + timedelta(days=2)).isoformat(),
        },
        format="json",
    )
    assert quiz_response.status_code == status.HTTP_201_CREATED
    quiz_id = quiz_response.data["id"]

    question_response = admin_client.post(
        "/api/v1/lms/quiz-questions/",
        {
            "quiz": quiz_id,
            "prompt": "What is 2 + 3?",
            "points": 1,
            "choices": [
                {"text": "4", "is_correct": False},
                {"text": "5", "is_correct": True},
            ],
        },
        format="json",
    )
    correct_choice = next(
        choice
        for choice in question_response.data["choices"]
        if choice["is_correct"]
    )
    publish = admin_client.post(
        f"/api/v1/lms/quizzes/{quiz_id}/publish/", {}, format="json"
    )
    assert publish.status_code == status.HTTP_200_OK

    student_client = APIClient()
    student_client.force_authenticate(student_user)
    portal = student_client.get("/api/v1/portal/student/")
    scheduled_quiz = portal.data["quizzes"][0]
    assert scheduled_quiz["is_open"] is False
    assert scheduled_quiz["available_from"] is not None

    submit_payload = {
        "answers": [
            {
                "question": str(question_response.data["id"]),
                "choice": str(correct_choice["id"]),
            }
        ]
    }
    closed_submit = student_client.post(
        f"/api/v1/portal/student/quizzes/{quiz_id}/submit/",
        submit_payload,
        format="json",
    )
    assert closed_submit.status_code == status.HTTP_400_BAD_REQUEST

    open_window = admin_client.patch(
        f"/api/v1/lms/quizzes/{quiz_id}/",
        {
            "available_from": (now - timedelta(hours=1)).isoformat(),
            "available_until": (now + timedelta(hours=1)).isoformat(),
        },
        format="json",
    )
    assert open_window.status_code == status.HTTP_200_OK

    portal = student_client.get("/api/v1/portal/student/")
    assert portal.data["quizzes"][0]["is_open"] is True
    submit = student_client.post(
        f"/api/v1/portal/student/quizzes/{quiz_id}/submit/",
        submit_payload,
        format="json",
    )
    assert submit.status_code == status.HTTP_201_CREATED
    assert submit.data["score"] == 1
