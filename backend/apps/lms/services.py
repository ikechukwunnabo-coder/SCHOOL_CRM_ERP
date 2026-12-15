from ipaddress import ip_address
from urllib.parse import urlparse

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.academics.models import ClassEnrolment, SubjectOffering
from apps.audit.services import log_event
from apps.core.storage import prepare_document_upload
from apps.employees.models import Employee
from apps.permissions.roles import (
    ADMIN_ROLES,
    EXAM_OFFICER,
    HOD,
    PRINCIPAL,
    REGISTRAR,
    TEACHING_ROLES,
    VICE_PRINCIPAL,
)
from apps.permissions.services import (
    get_user_role_names,
    user_can_access_campus_id,
    user_can_access_institution,
)
from apps.teaching.models import TeacherAssignment

from .models import (
    Announcement,
    Assignment,
    AssignmentSubmission,
    Classroom,
    DiscussionPost,
    DiscussionThread,
    LearningMaterial,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizChoice,
    QuizQuestion,
)

BROAD_LMS_ROLES = frozenset(
    (*ADMIN_ROLES, HOD, PRINCIPAL, VICE_PRINCIPAL, REGISTRAR, EXAM_OFFICER)
)
TEACHER_SCOPE_ROLES = frozenset(TEACHING_ROLES)


class LmsPermissionDenied(PermissionError):
    pass


def is_teacher_only(user) -> bool:
    roles = set(get_user_role_names(user))
    return bool(roles & TEACHER_SCOPE_ROLES) and not bool(roles & BROAD_LMS_ROLES)


def teacher_employee_for(user):
    if not getattr(user, "is_authenticated", False):
        return None
    return Employee.objects.filter(user=user, status=Employee.Status.ACTIVE).first()


def assigned_offering_ids(user):
    employee = teacher_employee_for(user)
    if employee is None:
        return []
    today = timezone.localdate()
    return list(
        TeacherAssignment.objects.filter(
            employee=employee,
            status=TeacherAssignment.Status.ACTIVE,
            start_date__lte=today,
            end_date__gte=today,
        ).values_list("offering_id", flat=True)
    )


def _assert_scope(user, offering):
    if getattr(user, "is_superuser", False):
        return
    if not user_can_access_institution(user, offering.institution_id):
        raise LmsPermissionDenied("cross_institution_access")
    if not user_can_access_campus_id(user, offering.campus_id):
        raise LmsPermissionDenied("cross_campus_access")


def ensure_offering_access(user, offering):
    _assert_scope(user, offering)
    if is_teacher_only(user) and offering.id not in set(assigned_offering_ids(user)):
        raise LmsPermissionDenied("offering_not_assigned")


def validate_external_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("external_url_must_be_https")
    host = parsed.hostname or ""
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise ValueError("external_url_must_be_public")
    try:
        address = ip_address(host)
    except ValueError:
        return value
    if not address.is_global:
        raise ValueError("external_url_must_be_public")
    return value


def visible_lms_queryset(user, queryset, offering_lookup):
    if user.is_superuser:
        return queryset
    queryset = queryset.filter(institution_id=user.institution_id)
    if is_teacher_only(user):
        offering_ids = assigned_offering_ids(user)
        if not offering_ids:
            return queryset.none()
        return queryset.filter(**{f"{offering_lookup}__in": offering_ids})
    if user.campus_id:
        return queryset.filter(campus_id=user.campus_id)
    return queryset


def student_offering_ids(student):
    enrolments = ClassEnrolment.objects.filter(
        student=student,
        status=ClassEnrolment.Status.ACTIVE,
    ).select_related("session", "class_level", "arm")
    offering_ids = []
    for enrolment in enrolments:
        filters = Q(
            session_id=enrolment.session_id,
            class_level_id=enrolment.class_level_id,
        )
        filters &= (
            Q(arm_id=enrolment.arm_id)
            if enrolment.arm_id
            else Q(arm__isnull=True)
        )
        offering_ids.extend(
            SubjectOffering.objects.filter(filters).values_list("id", flat=True)
        )
    return list(dict.fromkeys(offering_ids))


def published_materials_for_student(student):
    offering_ids = student_offering_ids(student)
    if not offering_ids:
        return LearningMaterial.objects.none()
    return (
        LearningMaterial.objects.filter(
            institution_id=student.institution_id,
            classroom__offering_id__in=offering_ids,
            classroom__status=Classroom.Status.PUBLISHED,
            status=LearningMaterial.Status.PUBLISHED,
        )
        .select_related(
            "classroom",
            "classroom__offering",
            "classroom__offering__subject",
        )
        .order_by(
            "classroom__offering__subject__name",
            "title",
            "created_at",
        )
    )


def published_material_for_student(student, material_id):
    return published_materials_for_student(student).filter(pk=material_id).first()


def published_discussions_for_student(student):
    offering_ids = student_offering_ids(student)
    if not offering_ids:
        return DiscussionThread.objects.none()
    return (
        DiscussionThread.objects.filter(
            institution_id=student.institution_id,
            classroom__offering_id__in=offering_ids,
            classroom__status=Classroom.Status.PUBLISHED,
            status__in=[DiscussionThread.Status.PUBLISHED, DiscussionThread.Status.LOCKED],
        )
        .select_related(
            "classroom",
            "classroom__offering",
            "classroom__offering__subject",
        )
        .order_by("-published_at", "-created_at", "title")
    )


def published_discussion_for_student(student, thread_id):
    return published_discussions_for_student(student).filter(pk=thread_id).first()


def ensure_student_discussion_access(student, thread):
    if (
        thread.status == DiscussionThread.Status.DRAFT
        or thread.classroom.status != Classroom.Status.PUBLISHED
    ):
        raise LmsPermissionDenied("discussion_not_available")
    if not published_discussions_for_student(student).filter(pk=thread.pk).exists():
        raise LmsPermissionDenied("discussion_not_available")


@transaction.atomic
def create_discussion_post(student, thread, *, body, actor=None):
    ensure_student_discussion_access(student, thread)
    if thread.status == DiscussionThread.Status.LOCKED:
        raise ValueError("discussion_locked")
    body = (body or "").strip()
    if not body:
        raise ValueError("discussion_post_requires_body")
    post = DiscussionPost.objects.create(
        thread=thread,
        student=student,
        author=actor or student.user,
        body=body,
        institution_id=thread.institution_id,
        campus_id=thread.campus_id,
        created_by=actor or student.user,
        updated_by=actor or student.user,
    )
    log_event(
        "lms.discussion_posted",
        actor=actor or student.user,
        target_type="DiscussionPost",
        target_id=post.pk,
        institution_id=post.institution_id,
        campus_id=post.campus_id,
        change_summary={
            "thread_id": str(thread.id),
            "student_id": str(student.id),
        },
    )
    return post


@transaction.atomic
def create_staff_discussion_post(actor, thread, *, body):
    if (
        thread.status != DiscussionThread.Status.PUBLISHED
        or thread.classroom.status != Classroom.Status.PUBLISHED
    ):
        raise ValueError("discussion_not_available")
    body = (body or "").strip()
    if not body:
        raise ValueError("discussion_post_requires_body")
    post = DiscussionPost.objects.create(
        thread=thread,
        student=None,
        author=actor,
        body=body,
        institution_id=thread.institution_id,
        campus_id=thread.campus_id,
        created_by=actor,
        updated_by=actor,
    )
    log_event(
        "lms.discussion_posted",
        actor=actor,
        target_type="DiscussionPost",
        target_id=post.pk,
        institution_id=post.institution_id,
        campus_id=post.campus_id,
        change_summary={"thread_id": str(thread.id), "staff_reply": True},
    )
    return post


@transaction.atomic
def moderate_discussion_post(actor, post, *, hidden):
    previous_hidden = post.is_hidden
    post.is_hidden = hidden
    post.hidden_by = actor if hidden else None
    post.hidden_at = timezone.now() if hidden else None
    post.updated_by = actor
    post.save(
        update_fields=[
            "is_hidden",
            "hidden_by",
            "hidden_at",
            "updated_by",
            "updated_at",
        ]
    )
    log_event(
        "lms.discussion_post_moderated",
        actor=actor,
        target_type="DiscussionPost",
        target_id=post.pk,
        institution_id=post.institution_id,
        campus_id=post.campus_id,
        change_summary={
            "thread_id": str(post.thread_id),
            "previous_hidden": previous_hidden,
            "hidden": hidden,
        },
    )
    return post


def published_announcements_for_student(student):
    offering_ids = student_offering_ids(student)
    if not offering_ids:
        return Announcement.objects.none()
    return (
        Announcement.objects.filter(
            institution_id=student.institution_id,
            classroom__offering_id__in=offering_ids,
            classroom__status=Classroom.Status.PUBLISHED,
            status=Announcement.Status.PUBLISHED,
        )
        .select_related(
            "classroom",
            "classroom__offering",
            "classroom__offering__subject",
        )
        .order_by("-published_at", "-created_at", "title")
    )


def published_assignments_for_student(student):
    offering_ids = student_offering_ids(student)
    if not offering_ids:
        return Assignment.objects.none()
    return (
        Assignment.objects.filter(
            institution_id=student.institution_id,
            classroom__offering_id__in=offering_ids,
            classroom__status=Classroom.Status.PUBLISHED,
            status=Assignment.Status.PUBLISHED,
        )
        .select_related(
            "classroom",
            "classroom__offering",
            "classroom__offering__subject",
        )
        .order_by("due_at", "title", "created_at")
    )


def published_assignment_for_student(student, assignment_id):
    return published_assignments_for_student(student).filter(pk=assignment_id).first()


def submissions_for_student(student, assignment_ids):
    return AssignmentSubmission.objects.filter(
        student=student,
        assignment_id__in=list(assignment_ids),
    ).select_related("assignment", "graded_by")


def ensure_student_assignment_access(student, assignment):
    if (
        assignment.status != Assignment.Status.PUBLISHED
        or assignment.classroom.status != Classroom.Status.PUBLISHED
    ):
        raise LmsPermissionDenied("assignment_not_available")
    if not published_assignments_for_student(student).filter(pk=assignment.pk).exists():
        raise LmsPermissionDenied("assignment_not_available")


def _submission_file(uploaded):
    if not uploaded:
        return None
    name, _content_type, _size = prepare_document_upload(uploaded)
    uploaded.seek(0)
    return ContentFile(uploaded.read(), name=name)


@transaction.atomic
def submit_assignment(student, assignment, *, text_response="", file=None, actor=None):
    ensure_student_assignment_access(student, assignment)
    text_response = (text_response or "").strip()
    prepared_file = _submission_file(file)
    submission = AssignmentSubmission.objects.filter(
        assignment=assignment,
        student=student,
    ).first()
    if submission is None:
        if not text_response and prepared_file is None:
            raise ValueError("submission_requires_response")
        submission = AssignmentSubmission(
            assignment=assignment,
            student=student,
            institution_id=assignment.institution_id,
            campus_id=assignment.campus_id,
            created_by=actor or student.user,
        )
    else:
        if prepared_file is not None and submission.file:
            submission.file.delete(save=False)
        if not text_response and prepared_file is None and not submission.file:
            raise ValueError("submission_requires_response")
    submission.text_response = text_response
    if prepared_file is not None:
        submission.file = prepared_file
    submission.submitted_at = timezone.now()
    submission.status = AssignmentSubmission.Status.SUBMITTED
    submission.score = None
    submission.teacher_comment = ""
    submission.graded_by = None
    submission.graded_at = None
    submission.updated_by = actor or student.user
    submission.save()
    log_event(
        "lms.assignment_submitted",
        actor=actor or student.user,
        target_type="AssignmentSubmission",
        target_id=submission.pk,
        institution_id=submission.institution_id,
        campus_id=submission.campus_id,
        metadata={"assignment_id": str(assignment.pk)},
    )
    return submission


@transaction.atomic
def review_assignment_submission(
    actor,
    submission,
    *,
    status,
    score=None,
    teacher_comment="",
):
    if status not in {
        AssignmentSubmission.Status.GRADED,
        AssignmentSubmission.Status.RETURNED,
    }:
        raise ValueError("invalid_submission_status")
    if score is not None and score > submission.assignment.max_score:
        raise ValueError("score_exceeds_max")
    submission.status = status
    submission.score = score
    submission.teacher_comment = (teacher_comment or "").strip()
    submission.graded_by = actor
    submission.graded_at = timezone.now()
    submission.updated_by = actor
    submission.save(
        update_fields=[
            "status",
            "score",
            "teacher_comment",
            "graded_by",
            "graded_at",
            "updated_by",
            "updated_at",
        ]
    )
    log_event(
        "lms.submission_reviewed",
        actor=actor,
        target_type="AssignmentSubmission",
        target_id=submission.pk,
        institution_id=submission.institution_id,
        campus_id=submission.campus_id,
        metadata={
            "assignment_id": str(submission.assignment_id),
            "status": status,
            "score": str(score) if score is not None else None,
        },
    )
    return submission


def published_quizzes_for_student(student):
    offering_ids = student_offering_ids(student)
    if not offering_ids:
        return Quiz.objects.none()
    return (
        Quiz.objects.filter(
            institution_id=student.institution_id,
            classroom__offering_id__in=offering_ids,
            classroom__status=Classroom.Status.PUBLISHED,
            status__in=[Quiz.Status.PUBLISHED, Quiz.Status.CLOSED],
        )
        .select_related(
            "classroom",
            "classroom__offering",
            "classroom__offering__subject",
        )
        .prefetch_related("questions__choices")
        .order_by("-published_at", "-created_at", "title")
    )


def published_quiz_for_student(student, quiz_id):
    return published_quizzes_for_student(student).filter(pk=quiz_id).first()


def attempts_for_student(student, quiz_ids):
    return QuizAttempt.objects.filter(
        student=student,
        quiz_id__in=list(quiz_ids),
    ).select_related("quiz")


def quiz_is_open(quiz, *, at=None):
    if quiz.status != Quiz.Status.PUBLISHED:
        return False
    now = at or timezone.now()
    if quiz.available_from and now < quiz.available_from:
        return False
    if quiz.available_until and now > quiz.available_until:
        return False
    return True


def ensure_student_quiz_access(student, quiz):
    if (
        quiz.status not in {Quiz.Status.PUBLISHED, Quiz.Status.CLOSED}
        or quiz.classroom.status != Classroom.Status.PUBLISHED
    ):
        raise LmsPermissionDenied("quiz_not_available")
    if not published_quizzes_for_student(student).filter(pk=quiz.pk).exists():
        raise LmsPermissionDenied("quiz_not_available")


@transaction.atomic
def create_quiz_question(actor, quiz, *, prompt, points, order=None, choices):
    prompt = (prompt or "").strip()
    if not prompt:
        raise ValueError("quiz_question_requires_prompt")
    if points is None or points < 1:
        raise ValueError("quiz_question_requires_points")
    choices = list(choices or [])
    if len(choices) < 2:
        raise ValueError("quiz_question_requires_two_choices")
    correct = [choice for choice in choices if choice.get("is_correct")]
    if len(correct) != 1:
        raise ValueError("quiz_question_requires_one_correct_choice")
    normalized = []
    for index, choice in enumerate(choices):
        text = (choice.get("text") or "").strip()
        if not text:
            raise ValueError("quiz_choice_requires_text")
        normalized.append(
            {
                "text": text,
                "is_correct": bool(choice.get("is_correct")),
                "order": choice.get("order", index),
            }
        )
    question_order = (
        order if order is not None else quiz.questions.count() + 1
    )
    question = QuizQuestion.objects.create(
        quiz=quiz,
        prompt=prompt,
        points=points,
        order=question_order,
        institution_id=quiz.institution_id,
        campus_id=quiz.campus_id,
        created_by=actor,
        updated_by=actor,
    )
    QuizChoice.objects.bulk_create(
        [
            QuizChoice(
                question=question,
                text=choice["text"],
                is_correct=choice["is_correct"],
                order=choice["order"],
                institution_id=quiz.institution_id,
                created_by=actor,
                updated_by=actor,
            )
            for choice in normalized
        ]
    )
    log_event(
        "lms.quiz_question_created",
        actor=actor,
        target_type="QuizQuestion",
        target_id=question.pk,
        institution_id=question.institution_id,
        campus_id=question.campus_id,
        metadata={"quiz_id": str(quiz.pk)},
    )
    return question


def validate_quiz_for_publish(quiz):
    questions = list(quiz.questions.prefetch_related("choices"))
    if not questions:
        raise ValueError("quiz_requires_questions")
    for question in questions:
        choices = list(question.choices.all())
        if len(choices) < 2:
            raise ValueError("quiz_question_requires_two_choices")
        if sum(1 for choice in choices if choice.is_correct) != 1:
            raise ValueError("quiz_question_requires_one_correct_choice")


@transaction.atomic
def submit_quiz_attempt(student, quiz, *, answers, actor=None):
    ensure_student_quiz_access(student, quiz)
    if not quiz_is_open(quiz):
        raise ValueError("quiz_not_open")
    if QuizAttempt.objects.filter(quiz=quiz, student=student).exists():
        raise ValueError("quiz_already_submitted")
    questions = list(quiz.questions.prefetch_related("choices"))
    if not questions:
        raise ValueError("quiz_requires_questions")
    answer_rows = list(answers or [])
    submitted = {}
    for answer in answer_rows:
        question_id = answer["question"]
        if question_id in submitted:
            raise ValueError("quiz_answer_duplicate_question")
        submitted[question_id] = answer["choice"]
    if set(submitted) != {question.id for question in questions}:
        raise ValueError("quiz_requires_all_answers")
    choices_by_question = {
        question.id: {choice.id: choice for choice in question.choices.all()}
        for question in questions
    }
    max_score = sum(question.points for question in questions)
    score = 0
    answer_objects = []
    for question in questions:
        selected = choices_by_question[question.id].get(submitted[question.id])
        if selected is None:
            raise ValueError("quiz_answer_choice_invalid")
        awarded = question.points if selected.is_correct else 0
        score += awarded
        answer_objects.append(
            QuizAnswer(
                question=question,
                selected_choice=selected,
                is_correct=selected.is_correct,
                points_awarded=awarded,
                institution_id=quiz.institution_id,
                created_by=actor or student.user,
                updated_by=actor or student.user,
            )
        )
    attempt = QuizAttempt.objects.create(
        quiz=quiz,
        student=student,
        score=score,
        max_score=max_score,
        institution_id=quiz.institution_id,
        campus_id=quiz.campus_id,
        created_by=actor or student.user,
        updated_by=actor or student.user,
    )
    for answer in answer_objects:
        answer.attempt = attempt
    QuizAnswer.objects.bulk_create(answer_objects)
    log_event(
        "lms.quiz_attempt_submitted",
        actor=actor or student.user,
        target_type="QuizAttempt",
        target_id=attempt.pk,
        institution_id=attempt.institution_id,
        campus_id=attempt.campus_id,
        metadata={
            "quiz_id": str(quiz.pk),
            "student_id": str(student.pk),
            "score": score,
            "max_score": max_score,
        },
    )
    return attempt


@transaction.atomic
def review_quiz_attempt(actor, attempt, *, score):
    if score is None or score < 0 or score > attempt.max_score:
        raise ValueError("invalid_quiz_score")
    previous_score = attempt.score
    attempt.score = score
    attempt.updated_by = actor
    attempt.save(update_fields=["score", "updated_by", "updated_at"])
    log_event(
        "lms.quiz_attempt_reviewed",
        actor=actor,
        target_type="QuizAttempt",
        target_id=attempt.pk,
        institution_id=attempt.institution_id,
        campus_id=attempt.campus_id,
        change_summary={
            "previous_score": previous_score,
            "score": score,
            "max_score": attempt.max_score,
        },
    )
    return attempt
