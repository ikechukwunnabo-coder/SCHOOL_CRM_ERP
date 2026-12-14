from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Max, Q, Sum
from django.utils import timezone

from apps.academics.models import ClassEnrolment
from apps.attendance.models import (
    AttendanceRecord,
    AttendanceSession,
    TeacherAttendanceRecord,
)
from apps.audit.services import log_event
from apps.employees.models import Employee
from apps.lms.models import (
    Announcement,
    Assignment,
    AssignmentSubmission,
    Classroom,
    DiscussionThread,
    LearningMaterial,
    Quiz,
    QuizAttempt,
)
from apps.lms.services import quiz_is_open
from apps.permissions.roles import (
    ADMIN_ROLES,
    HOD,
    PRINCIPAL,
    VICE_PRINCIPAL,
    role_matches,
)
from apps.permissions.services import (
    get_user_role_names,
    user_can_access_campus_id,
    user_can_access_institution,
)

from .models import (
    TeacherAssignment,
    TeacherWorkloadPolicy,
    Timetable,
    TimetableSlot,
)

DEFAULT_WORKLOAD_MAX_HOURS = getattr(
    settings, "TEACHING_DEFAULT_WORKLOAD_MAX_HOURS", 40
)
APPROVER_ROLES = frozenset((*ADMIN_ROLES, HOD, PRINCIPAL, VICE_PRINCIPAL))


class TeachingError(ValueError):
    pass


def _audit(actor, action, obj, **kwargs):
    log_event(
        action,
        actor=actor,
        target_type=type(obj).__name__,
        target_id=obj.pk,
        institution_id=getattr(obj, "institution_id", None),
        campus_id=getattr(obj, "campus_id", None),
        **kwargs,
    )


def _pk(value):
    return getattr(value, "pk", value)


def ensure_scope(user, institution_id, campus_id=None):
    if getattr(user, "is_superuser", False):
        return
    if not user_can_access_institution(user, _pk(institution_id)):
        raise TeachingError("cross_institution_access")
    if not user_can_access_campus_id(user, _pk(campus_id)):
        raise TeachingError("cross_campus_access")


def resolve_workload_policy(
    *, institution=None, institution_id=None, campus=None, campus_id=None, on_date=None
):
    institution_id = _pk(institution if institution is not None else institution_id)
    campus_id = _pk(campus if campus is not None else campus_id)
    effective_on = on_date or timezone.localdate()
    qs = TeacherWorkloadPolicy.objects.filter(
        institution_id=institution_id,
        effective_from__lte=effective_on,
    ).filter(Q(effective_to__isnull=True) | Q(effective_to__gte=effective_on))
    if campus_id is not None:
        campus_policy = qs.filter(campus_id=campus_id).order_by("-effective_from").first()
        if campus_policy:
            return campus_policy
    institution_policy = qs.filter(campus_id__isnull=True).order_by("-effective_from").first()
    if institution_policy:
        return institution_policy
    return TeacherWorkloadPolicy(
        institution_id=institution_id,
        campus_id=campus_id,
        effective_from=effective_on,
        max_hours=DEFAULT_WORKLOAD_MAX_HOURS,
    )


def bootstrap_default_workload_policy(
    *, institution, campus=None, effective_from=None, name="Default workload"
):
    effective_from = effective_from or timezone.localdate()
    existing = resolve_workload_policy(
        institution=institution, campus=campus, on_date=effective_from
    )
    if not existing._state.adding:
        return existing
    policy = TeacherWorkloadPolicy.objects.create(
        institution=institution,
        campus=campus,
        name=name,
        effective_from=effective_from,
        max_hours=DEFAULT_WORKLOAD_MAX_HOURS,
    )
    _audit(None, "teaching.workload_policy_bootstrapped", policy)
    return policy


def resolve_teacher_scope(user):
    employee = Employee.objects.filter(user=user, status=Employee.Status.ACTIVE).first()
    if not employee:
        return []
    today = timezone.localdate()
    return list(
        TeacherAssignment.objects.filter(
            employee=employee,
            status=TeacherAssignment.Status.ACTIVE,
            start_date__lte=today,
            end_date__gte=today,
        ).select_related(
            "offering",
            "offering__subject",
            "class_level",
            "arm",
            "session",
            "term",
        )
    )


def workload_hours(employee):
    return (
        TeacherAssignment.objects.filter(
            employee=employee,
            status=TeacherAssignment.Status.ACTIVE,
        ).aggregate(total=Sum("workload_hours"))["total"]
        or 0
    )


def close_assignment(actor, assignment, *, end_date=None):
    if assignment.status == TeacherAssignment.Status.CLOSED:
        return assignment
    end_date = end_date or timezone.localdate() - timedelta(days=1)
    with transaction.atomic():
        locked = TeacherAssignment.objects.select_for_update().get(pk=assignment.pk)
        if locked.status == TeacherAssignment.Status.CLOSED:
            return locked
        locked.status = TeacherAssignment.Status.CLOSED
        locked.end_date = end_date
        locked.save(update_fields=["status", "end_date", "updated_at"])
    _audit(actor, "teaching.assignment_closed", locked)
    return locked


def assign_teacher(
    actor, *, offering, employee, role, start_date, end_date, workload_hours=0, reassign=False
):
    if employee.status != Employee.Status.ACTIVE:
        raise TeachingError("inactive_employee")
    if end_date < start_date:
        raise TeachingError("invalid_assignment_dates")
    ensure_scope(actor, offering.institution_id, offering.campus_id)
    ensure_scope(actor, employee.institution_id, employee.campus_id)
    if employee.institution_id != offering.institution_id:
        raise TeachingError("cross_institution_assignment")
    if offering.campus_id and employee.campus_id and offering.campus_id != employee.campus_id:
        raise TeachingError("cross_campus_assignment")
    if offering.session.is_closed:
        raise TeachingError("closed_session")
    policy = resolve_workload_policy(
        institution_id=offering.institution_id,
        campus_id=offering.campus_id,
        on_date=start_date,
    )
    with transaction.atomic():
        previous = TeacherAssignment.objects.filter(
            offering=offering,
            role=role,
            status=TeacherAssignment.Status.ACTIVE,
        ).first()
        if previous and not reassign:
            raise TeachingError("assignment_exists")
        if previous:
            close_assignment(actor, previous, end_date=start_date - timedelta(days=1))
        active = TeacherAssignment.objects.filter(
            employee=employee,
            status=TeacherAssignment.Status.ACTIVE,
        )
        if previous:
            active = active.exclude(pk=previous.pk)
        current_workload = active.aggregate(total=Sum("workload_hours"))["total"] or 0
        if current_workload + workload_hours > policy.max_hours:
            raise TeachingError("workload_exceeded")
        assignment = TeacherAssignment.objects.create(
            institution_id=offering.institution_id,
            campus_id=offering.campus_id,
            session=offering.session,
            term=offering.term,
            class_level=offering.class_level,
            arm=offering.arm,
            offering=offering,
            employee=employee,
            role=role,
            start_date=start_date,
            end_date=end_date,
            workload_hours=workload_hours,
            authorized_by=actor,
        )
    _audit(actor, "teaching.assignment_created", assignment, change_summary={"role": role})
    return assignment


def create_timetable(actor, *, session, class_level, arm=None, name, version=1):
    ensure_scope(actor, session.institution_id, session.campus_id)
    timetable = Timetable.objects.create(
        session=session, class_level=class_level, arm=arm, name=name, version=version
    )
    _audit(actor, "teaching.timetable_created", timetable)
    return timetable


def ensure_timetable_editable(timetable):
    if timetable.status == Timetable.Status.PUBLISHED:
        raise TeachingError("published_timetable_requires_new_revision")


def ensure_slot_editable(slot):
    ensure_timetable_editable(slot.timetable)


def validate_recurrence(*, recurrence, interval=1, until=None):
    if recurrence not in TimetableSlot.Recurrence.values:
        raise TeachingError("invalid_recurrence")
    if not interval or interval < 1:
        raise TeachingError("invalid_recurrence_interval")


def update_timetable(actor, timetable, *, name=None, arm=None):
    ensure_scope(actor, timetable.institution_id, timetable.campus_id)
    ensure_timetable_editable(timetable)
    if name is not None:
        timetable.name = name
    if arm is not None:
        timetable.arm = arm
    timetable.save(update_fields=["name", "arm", "updated_at"])
    _audit(actor, "teaching.timetable_updated", timetable)
    return timetable


def create_timetable_revision(actor, timetable):
    ensure_scope(actor, timetable.institution_id, timetable.campus_id)
    version = (
        Timetable.objects.filter(
            session_id=timetable.session_id,
            class_level_id=timetable.class_level_id,
            arm_id=timetable.arm_id,
        ).aggregate(latest=Max("version"))["latest"]
        or 0
    ) + 1
    revision = Timetable.objects.create(
        session=timetable.session,
        class_level=timetable.class_level,
        arm=timetable.arm,
        revision_of=timetable,
        name=timetable.name,
        version=version,
        status=Timetable.Status.DRAFT,
    )
    for slot in timetable.slots.all():
        TimetableSlot.objects.create(
            timetable=revision,
            day_of_week=slot.day_of_week,
            period=slot.period,
            offering=slot.offering,
            employee=slot.employee,
            room=slot.room,
            recurrence=slot.recurrence,
            recurrence_interval=slot.recurrence_interval,
            recurrence_until=slot.recurrence_until,
        )
    _audit(
        actor,
        "teaching.timetable_revision_created",
        revision,
        change_summary={"version": version},
    )
    return revision


def _check_approval_role(actor):
    if getattr(actor, "is_superuser", False):
        return
    if not role_matches(get_user_role_names(actor), APPROVER_ROLES):
        raise TeachingError("timetable_approval_not_permitted")


def approve_timetable(actor, timetable):
    ensure_scope(actor, timetable.institution_id, timetable.campus_id)
    ensure_timetable_editable(timetable)
    _check_approval_role(actor)
    if timetable.approved_at:
        raise TeachingError("timetable_already_approved")
    timetable.approved_by = actor
    timetable.approved_at = timezone.now()
    timetable.save(update_fields=["approved_by", "approved_at", "updated_at"])
    _audit(actor, "teaching.timetable_approved", timetable)
    return timetable


def publish_timetable(actor, timetable):
    ensure_scope(actor, timetable.institution_id, timetable.campus_id)
    ensure_timetable_editable(timetable)
    _check_approval_role(actor)
    if not timetable.approved_at:
        raise TeachingError("timetable_not_approved")
    timestamp = timezone.now()
    timetable.status = Timetable.Status.PUBLISHED
    timetable.published_by = actor
    timetable.published_at = timestamp
    timetable.save(
        update_fields=["status", "published_by", "published_at", "updated_at"]
    )
    _audit(actor, "teaching.timetable_published", timetable)
    return timetable


def check_slot_conflicts(*, timetable, day_of_week, period, employee, room, offering):
    qs = TimetableSlot.objects.filter(
        timetable__session_id=timetable.session_id,
        day_of_week=day_of_week,
        period=period,
    )
    if qs.filter(employee=employee).exists():
        raise TeachingError("teacher_double_booked")
    if qs.filter(
        timetable__class_level_id=timetable.class_level_id, timetable__arm_id=timetable.arm_id
    ).exists():
        raise TeachingError("class_double_booked")
    if room and qs.filter(room__iexact=room).exists():
        raise TeachingError("room_double_booked")
    if offering.session_id != timetable.session_id:
        raise TeachingError("offering_session_mismatch")


def add_slot(
    actor,
    *,
    timetable,
    day_of_week,
    period,
    offering,
    employee,
    room,
    recurrence=TimetableSlot.Recurrence.WEEKLY,
    recurrence_interval=1,
    recurrence_until=None,
):
    validate_recurrence(
        recurrence=recurrence, interval=recurrence_interval, until=recurrence_until
    )
    with transaction.atomic():
        locked = Timetable.objects.select_for_update().get(pk=timetable.pk)
        ensure_scope(actor, locked.institution_id, locked.campus_id)
        ensure_timetable_editable(locked)
        check_slot_conflicts(
            timetable=locked,
            day_of_week=day_of_week,
            period=period,
            employee=employee,
            room=room,
            offering=offering,
        )
        slot = TimetableSlot.objects.create(
            timetable=locked,
            day_of_week=day_of_week,
            period=period,
            offering=offering,
            employee=employee,
            room=room,
            recurrence=recurrence,
            recurrence_interval=recurrence_interval,
            recurrence_until=recurrence_until,
        )
    _audit(actor, "teaching.slot_created", slot)
    return slot


def update_slot(actor, slot, **changes):
    ensure_scope(actor, slot.institution_id, slot.campus_id)
    ensure_slot_editable(slot)
    allowed = {
        "day_of_week",
        "period",
        "offering",
        "employee",
        "room",
        "recurrence",
        "recurrence_interval",
        "recurrence_until",
    }
    unknown = set(changes) - allowed
    if unknown:
        raise TeachingError("invalid_slot_update")
    validate_recurrence(
        recurrence=changes.get("recurrence", slot.recurrence),
        interval=changes.get("recurrence_interval", slot.recurrence_interval),
        until=changes.get("recurrence_until", slot.recurrence_until),
    )
    for field, value in changes.items():
        setattr(slot, field, value)
    slot.save(update_fields=[*changes.keys(), "updated_at"])
    _audit(actor, "teaching.slot_updated", slot)
    return slot


TEACHER_PORTAL_WINDOW_DAYS = 14
TEACHER_PORTAL_LIMIT = 100
TEACHER_PORTAL_SUMMARY_LIMIT = 50


def _iso(value):
    return value.isoformat() if value else None


def _session_payload(session):
    if session is None:
        return None
    return {"id": session.id, "name": session.name, "code": session.code}


def _term_payload(term):
    if term is None:
        return None
    return {"id": term.id, "name": term.name, "code": term.code}


def _class_payload(value):
    if value is None:
        return None
    return {"id": value.id, "name": value.name, "code": value.code}


def _subject_payload(offering):
    return {
        "id": offering.subject_id,
        "name": offering.subject.name,
        "code": offering.subject.code,
    }


def _employee_name(employee):
    if employee is None:
        return ""
    return f"{employee.first_name} {employee.last_name}".strip()


def _empty_attendance_summary():
    summary = {status: 0 for status, _ in AttendanceRecord.Status.choices}
    summary["total"] = 0
    return summary


def _teacher_attendance_summary(rows):
    summary = _empty_attendance_summary()
    for row in rows:
        if row["status"] in summary:
            summary[row["status"]] += row["count"]
    summary["total"] = sum(
        value for key, value in summary.items() if key != "total"
    )
    approval = {
        status: 0 for status, _ in TeacherAttendanceRecord.ApprovalStatus.choices
    }
    for row in rows:
        if row.get("approval_status") in approval:
            approval[row["approval_status"]] += row["count"]
    approval["total"] = sum(
        value for key, value in approval.items() if key != "total"
    )
    return {"statuses": summary, "approval": approval}


def _teacher_profile(user, assignments):
    employee = (
        Employee.objects.filter(user=user)
        .select_related("institution", "campus")
        .first()
    )
    payload = {
        "employee_id": employee.id if employee else None,
        "employee_number": employee.employee_number if employee else None,
        "full_name": _employee_name(employee),
        "email": employee.email if employee else "",
        "institution_id": user.institution_id,
        "campus": _class_payload(employee.campus) if employee else None,
        "assignment_count": len(assignments),
        "workload_hours": sum(
            assignment.workload_hours or 0 for assignment in assignments
        ),
    }
    return payload


def _student_rows(assignments):
    student_map = {}
    counts = {}
    for assignment in assignments:
        enrolments = ClassEnrolment.objects.filter(
            session_id=assignment.session_id,
            class_level_id=assignment.class_level_id,
            arm_id=assignment.arm_id,
            status=ClassEnrolment.Status.ACTIVE,
        ).select_related("student")
        rows = list(enrolments)
        counts[assignment.offering_id] = len(rows)
        for enrolment in rows:
            student = enrolment.student
            entry = student_map.get(student.id)
            if entry is None:
                entry = {
                    "id": student.id,
                    "admission_number": student.admission_number,
                    "full_name": student.full_name,
                    "status": student.status,
                    "session": _session_payload(assignment.session),
                    "class_level": _class_payload(assignment.class_level),
                    "arm": _class_payload(assignment.arm),
                    "offering_ids": [],
                }
                student_map[student.id] = entry
            if assignment.offering_id not in entry["offering_ids"]:
                entry["offering_ids"].append(assignment.offering_id)
    return (
        sorted(student_map.values(), key=lambda row: row["admission_number"]),
        counts,
    )


def _timetable_rows(offering_ids):
    slots = (
        TimetableSlot.objects.filter(
            timetable__status=Timetable.Status.PUBLISHED,
            offering_id__in=offering_ids,
        )
        .select_related(
            "timetable",
            "timetable__session",
            "timetable__class_level",
            "timetable__arm",
            "offering__subject",
            "employee",
        )
        .order_by("day_of_week", "period")[:TEACHER_PORTAL_LIMIT]
    )
    return [
        {
            "id": slot.id,
            "day_of_week": slot.day_of_week,
            "period": slot.period,
            "room": slot.room,
            "recurrence": slot.recurrence,
            "teacher": _employee_name(slot.employee),
            "subject": _subject_payload(slot.offering),
            "session": _session_payload(slot.timetable.session),
            "class_level": _class_payload(slot.timetable.class_level),
            "arm": _class_payload(slot.timetable.arm),
            "timetable": {
                "id": slot.timetable_id,
                "name": slot.timetable.name,
                "version": slot.timetable.version,
            },
        }
        for slot in slots
    ]


def _attendance_rows(offering_ids, employee_ids):
    today = timezone.localdate()
    sessions = list(
        AttendanceSession.objects.filter(
            offering_id__in=offering_ids,
            attendance_date__gte=today - timedelta(days=TEACHER_PORTAL_WINDOW_DAYS),
        )
        .select_related(
            "offering__subject",
            "session",
            "term",
            "class_level",
            "arm",
        )
        .order_by("-attendance_date")[:TEACHER_PORTAL_SUMMARY_LIMIT]
    )
    session_ids = [session.id for session in sessions]
    count_rows = list(
        AttendanceRecord.objects.filter(attendance_session_id__in=session_ids)
        .values("attendance_session_id", "status")
        .annotate(count=Count("id"))
    )
    counts = {session_id: _empty_attendance_summary() for session_id in session_ids}
    for row in count_rows:
        summary = counts[row["attendance_session_id"]]
        summary[row["status"]] = row["count"]
        summary["total"] += row["count"]
    recent_sessions = [
        {
            "id": session.id,
            "date": _iso(session.attendance_date),
            "status": session.status,
            "subject": _subject_payload(session.offering),
            "session": _session_payload(session.session),
            "term": _term_payload(session.term),
            "class_level": _class_payload(session.class_level),
            "arm": _class_payload(session.arm),
            "attendance": counts[session.id],
        }
        for session in sessions
    ]
    summary = _empty_attendance_summary()
    for counts_row in counts.values():
        for key, value in counts_row.items():
            summary[key] += value

    teacher_records = list(
        TeacherAttendanceRecord.objects.filter(employee_id__in=employee_ids)
        .order_by("-attendance_date")[:TEACHER_PORTAL_SUMMARY_LIMIT]
    )
    teacher_summary_rows = list(
        TeacherAttendanceRecord.objects.filter(employee_id__in=employee_ids)
        .values("status", "approval_status")
        .annotate(count=Count("id"))
    )
    return {
        "summary": summary,
        "recent_sessions": recent_sessions,
        "teacher_summary": _teacher_attendance_summary(teacher_summary_rows),
        "teacher_recent": [
            {
                "id": record.id,
                "date": _iso(record.attendance_date),
                "status": record.status,
                "approval_status": record.approval_status,
            }
            for record in teacher_records
        ],
    }


def _material_rows(offering_ids):
    materials = (
        LearningMaterial.objects.filter(
            classroom__offering_id__in=offering_ids,
            classroom__status=Classroom.Status.PUBLISHED,
            status=LearningMaterial.Status.PUBLISHED,
        )
        .select_related("classroom", "classroom__offering__subject")
        .order_by("classroom__offering__subject__name", "title")[
            :TEACHER_PORTAL_LIMIT
        ]
    )
    counts = {}
    rows = []
    for material in materials:
        offering_id = material.classroom.offering_id
        counts[offering_id] = counts.get(offering_id, 0) + 1
        rows.append(
            {
                "id": material.id,
                "title": material.title,
                "description": material.description,
                "material_type": material.material_type,
                "classroom": {
                    "id": material.classroom_id,
                    "title": material.classroom.title,
                },
                "subject": _subject_payload(material.classroom.offering),
                "content": material.content,
                "external_url": material.external_url,
                "published_at": _iso(material.published_at),
                "has_download": bool(material.file),
            }
        )
    return rows, counts


def _classroom_ref(classroom):
    return {"id": classroom.id, "title": classroom.title}


def _announcement_rows(offering_ids):
    announcements = (
        Announcement.objects.filter(
            classroom__offering_id__in=offering_ids,
            classroom__status=Classroom.Status.PUBLISHED,
            status=Announcement.Status.PUBLISHED,
        )
        .select_related("classroom", "classroom__offering__subject")
        .order_by("-published_at", "-created_at", "title")[:TEACHER_PORTAL_LIMIT]
    )
    return [
        {
            "id": announcement.id,
            "title": announcement.title,
            "body": announcement.body,
            "classroom": _classroom_ref(announcement.classroom),
            "subject": _subject_payload(announcement.classroom.offering),
            "published_at": _iso(announcement.published_at),
        }
        for announcement in announcements
    ]


def _lms_assignment_rows(offering_ids):
    assignments = (
        Assignment.objects.filter(
            classroom__offering_id__in=offering_ids,
            classroom__status=Classroom.Status.PUBLISHED,
            status__in=[Assignment.Status.PUBLISHED, Assignment.Status.CLOSED],
        )
        .annotate(submission_count=Count("submissions", distinct=True))
        .select_related("classroom", "classroom__offering__subject")
        .order_by("-due_at", "-created_at", "title")[:TEACHER_PORTAL_LIMIT]
    )
    return [
        {
            "id": assignment.id,
            "title": assignment.title,
            "description": assignment.description,
            "status": assignment.status,
            "due_at": _iso(assignment.due_at),
            "max_score": assignment.max_score,
            "is_open": assignment.is_open,
            "classroom": _classroom_ref(assignment.classroom),
            "subject": _subject_payload(assignment.classroom.offering),
            "submission_count": assignment.submission_count,
            "published_at": _iso(assignment.published_at),
        }
        for assignment in assignments
    ]


def _submission_rows(offering_ids):
    submissions = (
        AssignmentSubmission.objects.filter(
            assignment__classroom__offering_id__in=offering_ids,
            assignment__classroom__status=Classroom.Status.PUBLISHED,
            assignment__status__in=[
                Assignment.Status.PUBLISHED,
                Assignment.Status.CLOSED,
            ],
        )
        .select_related(
            "assignment",
            "assignment__classroom",
            "assignment__classroom__offering__subject",
            "student",
        )
        .order_by("-submitted_at", "-created_at")[:TEACHER_PORTAL_LIMIT]
    )
    return [
        {
            "id": submission.id,
            "assignment": {
                "id": submission.assignment_id,
                "title": submission.assignment.title,
                "max_score": submission.assignment.max_score,
                "due_at": _iso(submission.assignment.due_at),
                "classroom": _classroom_ref(submission.assignment.classroom),
                "subject": _subject_payload(
                    submission.assignment.classroom.offering
                ),
            },
            "student": {
                "id": submission.student_id,
                "admission_number": submission.student.admission_number,
                "full_name": submission.student.full_name,
            },
            "status": submission.status,
            "text_response": submission.text_response,
            "has_file": bool(submission.file),
            "filename": (
                submission.file.name.rsplit("/", 1)[-1] if submission.file else ""
            ),
            "is_late": bool(
                submission.assignment.due_at
                and submission.submitted_at
                and submission.submitted_at > submission.assignment.due_at
            ),
            "submitted_at": _iso(submission.submitted_at),
            "score": (
                str(submission.score) if submission.score is not None else None
            ),
            "teacher_comment": submission.teacher_comment,
            "graded_at": _iso(submission.graded_at),
        }
        for submission in submissions
    ]


def _discussion_rows(offering_ids):
    threads = (
        DiscussionThread.objects.filter(
            classroom__offering_id__in=offering_ids,
            classroom__status=Classroom.Status.PUBLISHED,
            status__in=[
                DiscussionThread.Status.PUBLISHED,
                DiscussionThread.Status.LOCKED,
            ],
        )
        .annotate(post_count=Count("posts", distinct=True))
        .select_related("classroom", "classroom__offering__subject")
        .order_by("-published_at", "-created_at", "title")[:TEACHER_PORTAL_LIMIT]
    )
    return [
        {
            "id": thread.id,
            "title": thread.title,
            "body": thread.body,
            "status": thread.status,
            "classroom": _classroom_ref(thread.classroom),
            "subject": _subject_payload(thread.classroom.offering),
            "post_count": thread.post_count,
            "published_at": _iso(thread.published_at),
        }
        for thread in threads
    ]


def _quiz_rows(offering_ids):
    quizzes = (
        Quiz.objects.filter(
            classroom__offering_id__in=offering_ids,
            classroom__status=Classroom.Status.PUBLISHED,
            status__in=[Quiz.Status.PUBLISHED, Quiz.Status.CLOSED],
        )
        .annotate(
            question_count=Count("questions", distinct=True),
            attempt_count=Count("attempts", distinct=True),
        )
        .select_related("classroom", "classroom__offering__subject")
        .order_by("-published_at", "-created_at", "title")[:TEACHER_PORTAL_LIMIT]
    )
    return [
        {
            "id": quiz.id,
            "title": quiz.title,
            "instructions": quiz.instructions,
            "status": quiz.status,
            "available_from": _iso(quiz.available_from),
            "available_until": _iso(quiz.available_until),
            "is_open": quiz_is_open(quiz),
            "classroom": _classroom_ref(quiz.classroom),
            "subject": _subject_payload(quiz.classroom.offering),
            "question_count": quiz.question_count,
            "attempt_count": quiz.attempt_count,
            "published_at": _iso(quiz.published_at),
            "closed_at": _iso(quiz.closed_at),
        }
        for quiz in quizzes
    ]


def _quiz_attempt_rows(offering_ids):
    attempts = (
        QuizAttempt.objects.filter(
            quiz__classroom__offering_id__in=offering_ids,
            quiz__classroom__status=Classroom.Status.PUBLISHED,
            quiz__status__in=[Quiz.Status.PUBLISHED, Quiz.Status.CLOSED],
        )
        .select_related(
            "quiz",
            "quiz__classroom",
            "quiz__classroom__offering__subject",
            "student",
        )
        .order_by("-submitted_at", "-created_at")[:TEACHER_PORTAL_LIMIT]
    )
    return [
        {
            "id": attempt.id,
            "quiz": {
                "id": attempt.quiz_id,
                "title": attempt.quiz.title,
                "status": attempt.quiz.status,
                "is_open": quiz_is_open(attempt.quiz),
                "classroom": _classroom_ref(attempt.quiz.classroom),
                "subject": _subject_payload(attempt.quiz.classroom.offering),
            },
            "student": {
                "id": attempt.student_id,
                "admission_number": attempt.student.admission_number,
                "full_name": attempt.student.full_name,
            },
            "score": attempt.score,
            "max_score": attempt.max_score,
            "submitted_at": _iso(attempt.submitted_at),
        }
        for attempt in attempts
    ]


def teacher_portal_payload(user):
    assignments = resolve_teacher_scope(user)
    employee_ids = {assignment.employee_id for assignment in assignments}
    offering_ids = {assignment.offering_id for assignment in assignments}
    students, student_counts = _student_rows(assignments)
    materials, material_counts = _material_rows(offering_ids)
    announcements = _announcement_rows(offering_ids)
    lms_assignments = _lms_assignment_rows(offering_ids)
    submissions = _submission_rows(offering_ids)
    discussions = _discussion_rows(offering_ids)
    quizzes = _quiz_rows(offering_ids)
    quiz_attempts = _quiz_attempt_rows(offering_ids)
    return {
        "teacher": _teacher_profile(user, assignments),
        "assignments": [
            {
                "id": assignment.id,
                "role": assignment.role,
                "status": assignment.status,
                "start_date": _iso(assignment.start_date),
                "end_date": _iso(assignment.end_date),
                "workload_hours": assignment.workload_hours,
                "session": _session_payload(assignment.session),
                "term": _term_payload(assignment.term),
                "class_level": _class_payload(assignment.class_level),
                "arm": _class_payload(assignment.arm),
                "subject": _subject_payload(assignment.offering),
                "offering_id": assignment.offering_id,
                "student_count": student_counts.get(assignment.offering_id, 0),
                "published_material_count": material_counts.get(
                    assignment.offering_id, 0
                ),
            }
            for assignment in assignments
        ],
        "students": students,
        "timetable_slots": _timetable_rows(offering_ids),
        "attendance": _attendance_rows(offering_ids, employee_ids),
        "materials": materials,
        "announcements": announcements,
        "lms_assignments": lms_assignments,
        "submissions": submissions,
        "discussions": discussions,
        "quizzes": quizzes,
        "quiz_attempts": quiz_attempts,
    }
