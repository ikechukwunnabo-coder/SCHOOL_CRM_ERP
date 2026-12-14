from decimal import Decimal

from django.db.models import Count, DecimalField, Sum, Value
from django.db.models.functions import Coalesce
from django.urls import reverse

from apps.academics.models import ClassEnrolment, SubjectOffering
from apps.attendance.models import AttendanceRecord
from apps.examinations.models import ReportCard, ResultRecord
from apps.finance.models import Invoice
from apps.lms.models import LearningMaterial
from apps.lms.services import (
    attempts_for_student,
    published_announcements_for_student,
    published_assignments_for_student,
    published_discussions_for_student,
    published_materials_for_student,
    published_quizzes_for_student,
    quiz_is_open,
    submissions_for_student,
)
from apps.students.models import Student, StudentGuardian
from apps.teaching.models import Timetable

PORTAL_INVOICE_STATUSES = (
    Invoice.Status.ISSUED,
    Invoice.Status.PARTIALLY_PAID,
    Invoice.Status.PAID,
)


def _money(value) -> str:
    return str(value if value is not None else Decimal("0.00"))


def parent_links_for(user):
    links = StudentGuardian.objects.filter(
        guardian__user=user,
        guardian__institution_id=user.institution_id,
        portal_access=True,
        student__institution_id=user.institution_id,
    ).select_related(
        "guardian",
        "student",
        "student__campus",
        "student__institution",
    )
    if user.campus_id:
        links = links.filter(student__campus_id=user.campus_id)
    return links.order_by("student__admission_number", "guardian__last_name")


def _student_payload(student):
    return {
        "id": student.id,
        "admission_number": student.admission_number,
        "first_name": student.first_name,
        "last_name": student.last_name,
        "full_name": student.full_name,
        "status": student.status,
        "gender": student.gender,
        "date_of_birth": student.date_of_birth.isoformat(),
        "admission_date": student.admission_date.isoformat(),
        "institution_id": student.institution_id,
        "campus": (
            {
                "id": student.campus_id,
                "name": student.campus.name,
                "code": student.campus.code,
            }
            if student.campus_id
            else None
        ),
    }


def _guardian_payload(guardian):
    if guardian is None:
        return None
    return {
        "id": guardian.id,
        "full_name": guardian.full_name,
        "first_name": guardian.first_name,
        "last_name": guardian.last_name,
        "phone": guardian.phone,
        "email": guardian.email,
        "institution_id": guardian.institution_id,
    }


def _relationship_payload(link):
    return {
        "relationship": link.relationship,
        "is_primary": link.is_primary,
        "financial_responsibility": link.financial_responsibility,
        "authorized_pickup": link.authorized_pickup,
    }


def _enrolment_payload(enrolment):
    if enrolment is None:
        return None
    return {
        "id": enrolment.id,
        "status": enrolment.status,
        "session": {
            "id": enrolment.session_id,
            "name": enrolment.session.name,
            "code": enrolment.session.code,
        },
        "class_level": {
            "id": enrolment.class_level_id,
            "name": enrolment.class_level.name,
            "code": enrolment.class_level.code,
        },
        "arm": (
            {
                "id": enrolment.arm_id,
                "name": enrolment.arm.name,
                "code": enrolment.arm.code,
            }
            if enrolment.arm_id
            else None
        ),
    }


def _empty_attendance_summary():
    return {status: 0 for status, _ in AttendanceRecord.Status.choices}


def _attendance_counts(student_ids):
    summaries = {student_id: _empty_attendance_summary() for student_id in student_ids}
    rows = (
        AttendanceRecord.objects.filter(student_id__in=student_ids)
        .values("student_id", "status")
        .annotate(count=Count("id"))
    )
    for row in rows:
        summaries[row["student_id"]][row["status"]] = row["count"]
    return summaries


def _attendance_payload(summary):
    total = sum(summary.values())
    return {**summary, "total": total}


def _outstanding_balances(student_ids):
    rows = (
        Invoice.objects.filter(
            student_id__in=student_ids,
            status__in=PORTAL_INVOICE_STATUSES,
        )
        .values("student_id")
        .annotate(
            outstanding=Coalesce(
                Sum("balance_amount"),
                Value(Decimal("0.00")),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            )
        )
    )
    balances = {student_id: Decimal("0.00") for student_id in student_ids}
    for row in rows:
        balances[row["student_id"]] = row["outstanding"]
    return balances


def _current_enrolments(student_ids):
    enrolments = (
        ClassEnrolment.objects.filter(
            student_id__in=student_ids,
            status=ClassEnrolment.Status.ACTIVE,
        )
        .select_related("session", "class_level", "arm")
        .order_by("student_id", "-session__start_date")
    )
    current = {}
    for enrolment in enrolments:
        current.setdefault(enrolment.student_id, enrolment)
    return current


def parent_portal_payload(user):
    links = list(parent_links_for(user))
    student_ids = [link.student_id for link in links]
    attendance = _attendance_counts(student_ids)
    balances = _outstanding_balances(student_ids)
    enrolments = _current_enrolments(student_ids)
    children = []
    for link in links:
        children.append(
            {
                "student": _student_payload(link.student),
                "relationship": _relationship_payload(link),
                "current_enrolment": _enrolment_payload(enrolments.get(link.student_id)),
                "attendance": _attendance_payload(
                    attendance[link.student_id]
                ),
                "outstanding_balance": _money(balances[link.student_id]),
            }
        )
    guardian = _guardian_payload(links[0].guardian) if links else None
    return {"guardian": guardian, "children": children}


def _invoice_payload(invoice):
    return {
        "id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "currency": invoice.currency,
        "total_amount": _money(invoice.total_amount),
        "balance_amount": _money(invoice.balance_amount),
        "status": invoice.status,
        "issued_at": invoice.issued_at.isoformat() if invoice.issued_at else None,
        "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
    }


def _recent_attendance_payload(record):
    session = record.attendance_session
    return {
        "id": record.id,
        "date": session.attendance_date.isoformat(),
        "status": record.status,
        "class_level": session.class_level.name,
        "arm": session.arm.name if session.arm_id else None,
        "subject": session.offering.subject.name,
    }


def parent_child_payload(user, student_id):
    link = parent_links_for(user).filter(student_id=student_id).first()
    if link is None:
        return None
    attendance_rows = (
        AttendanceRecord.objects.filter(student_id=link.student_id)
        .values("status")
        .annotate(count=Count("id"))
    )
    attendance = _empty_attendance_summary()
    for row in attendance_rows:
        attendance[row["status"]] = row["count"]
    recent_attendance = (
        AttendanceRecord.objects.filter(student_id=link.student_id)
        .select_related(
            "attendance_session__class_level",
            "attendance_session__arm",
            "attendance_session__offering__subject",
        )
        .order_by("-attendance_session__attendance_date", "-created_at")[:20]
    )
    invoices = (
        Invoice.objects.filter(
            student_id=link.student_id,
            status__in=PORTAL_INVOICE_STATUSES,
        )
        .order_by("-created_at")[:25]
    )
    outstanding = (
        Invoice.objects.filter(
            student_id=link.student_id,
            status__in=PORTAL_INVOICE_STATUSES,
        ).aggregate(
            total=Coalesce(
                Sum("balance_amount"),
                Value(Decimal("0.00")),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            )
        )["total"]
    )
    enrolment = (
        ClassEnrolment.objects.filter(
            student_id=link.student_id,
            status=ClassEnrolment.Status.ACTIVE,
        )
        .select_related("session", "class_level", "arm")
        .order_by("-session__start_date")
        .first()
    )
    return {
        "guardian": _guardian_payload(link.guardian),
        "student": _student_payload(link.student),
        "relationship": _relationship_payload(link),
        "current_enrolment": _enrolment_payload(enrolment),
        "attendance": {
            "summary": _attendance_payload(attendance),
            "recent": [
                _recent_attendance_payload(record) for record in recent_attendance
            ],
        },
        "invoices": [_invoice_payload(invoice) for invoice in invoices],
        "outstanding_balance": _money(outstanding),
    }


def student_for_user(user):
    students = Student.objects.filter(
        user=user,
        institution_id=user.institution_id,
    ).select_related("institution", "campus")
    if user.campus_id:
        students = students.filter(campus_id=user.campus_id)
    return students.first()


def _academic_history(student):
    return ClassEnrolment.objects.filter(student=student).select_related(
        "session",
        "class_level",
        "arm",
    ).order_by("-session__start_date", "-created_at")


def _student_subjects(enrolment):
    if enrolment is None:
        return SubjectOffering.objects.none()
    offerings = SubjectOffering.objects.filter(
        session=enrolment.session,
        class_level=enrolment.class_level,
    )
    if enrolment.arm_id:
        offerings = offerings.filter(arm=enrolment.arm)
    else:
        offerings = offerings.filter(arm__isnull=True)
    return offerings.select_related("subject").order_by("subject__code")


def _subject_payload(offering):
    return {
        "id": offering.id,
        "subject": {
            "id": offering.subject_id,
            "name": offering.subject.name,
            "code": offering.subject.code,
        },
        "is_compulsory": offering.is_compulsory,
    }


def _timetable_payload(enrolment):
    if enrolment is None:
        return None
    timetables = Timetable.objects.filter(
        session=enrolment.session,
        class_level=enrolment.class_level,
        status=Timetable.Status.PUBLISHED,
    )
    if enrolment.arm_id:
        timetables = timetables.filter(arm=enrolment.arm)
    else:
        timetables = timetables.filter(arm__isnull=True)
    timetable = timetables.order_by("-version").first()
    if timetable is None:
        return None
    slots = timetable.slots.select_related(
        "offering__subject",
        "employee",
    ).order_by("day_of_week", "period")
    return {
        "id": timetable.id,
        "version": timetable.version,
        "status": timetable.status,
        "published_at": (
            timetable.published_at.isoformat() if timetable.published_at else None
        ),
        "slots": [
            {
                "id": slot.id,
                "day_of_week": slot.day_of_week,
                "period": slot.period,
                "subject": {
                    "id": slot.offering.subject_id,
                    "name": slot.offering.subject.name,
                    "code": slot.offering.subject.code,
                },
                "teacher": f"{slot.employee.first_name} {slot.employee.last_name}".strip(),
                "room": slot.room,
                "recurrence": slot.recurrence,
            }
            for slot in slots
        ],
    }


def _published_results(student):
    return ResultRecord.objects.filter(
        student=student,
        status=ResultRecord.Status.PUBLISHED,
    ).select_related(
        "offering__subject",
        "session",
        "term",
    ).order_by("-published_at", "-session__start_date", "offering__subject__code")[:50]


def _result_payload(result):
    return {
        "id": result.id,
        "subject": {
            "id": result.offering.subject_id,
            "name": result.offering.subject.name,
            "code": result.offering.subject.code,
        },
        "session": {
            "id": result.session_id,
            "name": result.session.name,
            "code": result.session.code,
        },
        "term": (
            {
                "id": result.term_id,
                "name": result.term.name,
                "code": result.term.code,
            }
            if result.term_id
            else None
        ),
        "total_score": _money(result.total_score) if result.total_score is not None else None,
        "grade": result.grade,
        "remark": result.remark,
        "status": result.status,
        "published_at": (
            result.published_at.isoformat() if result.published_at else None
        ),
    }


def _published_report_cards(student):
    return ReportCard.objects.filter(
        student=student,
        status=ReportCard.Status.PUBLISHED,
    ).select_related("session", "term").order_by("-published_at", "-version")[:25]


def _report_card_payload(report_card):
    return {
        "id": report_card.id,
        "reference": report_card.reference,
        "version": report_card.version,
        "status": report_card.status,
        "session": {
            "id": report_card.session_id,
            "name": report_card.session.name,
            "code": report_card.session.code,
        },
        "term": (
            {
                "id": report_card.term_id,
                "name": report_card.term.name,
                "code": report_card.term.code,
            }
            if report_card.term_id
            else None
        ),
        "published_at": (
            report_card.published_at.isoformat()
            if report_card.published_at
            else None
        ),
        "has_download": bool(report_card.file),
        "download_path": reverse(
            "student-portal-report-card-download",
            kwargs={"report_card_id": report_card.id},
        ),
    }


def _student_recent_attendance(student_id):
    return AttendanceRecord.objects.filter(student_id=student_id).select_related(
        "attendance_session__class_level",
        "attendance_session__arm",
        "attendance_session__offering__subject",
    ).order_by("-attendance_session__attendance_date", "-created_at")[:20]


def _announcement_payload(announcement):
    subject = announcement.classroom.offering.subject
    return {
        "id": announcement.id,
        "title": announcement.title,
        "body": announcement.body,
        "classroom": {
            "id": announcement.classroom_id,
            "title": announcement.classroom.title,
        },
        "subject": {
            "id": subject.id,
            "name": subject.name,
            "code": subject.code,
        },
        "published_at": (
            announcement.published_at.isoformat()
            if announcement.published_at
            else None
        ),
    }


def _material_payload(material):
    subject = material.classroom.offering.subject
    has_download = (
        material.material_type == LearningMaterial.MaterialType.FILE
        and bool(material.file)
    )
    return {
        "id": material.id,
        "title": material.title,
        "description": material.description,
        "material_type": material.material_type,
        "classroom": {
            "id": material.classroom_id,
            "title": material.classroom.title,
        },
        "subject": {
            "id": subject.id,
            "name": subject.name,
            "code": subject.code,
        },
        "content": (
            material.content
            if material.material_type == LearningMaterial.MaterialType.NOTE
            else ""
        ),
        "external_url": (
            material.external_url
            if material.material_type == LearningMaterial.MaterialType.LINK
            else ""
        ),
        "published_at": (
            material.published_at.isoformat() if material.published_at else None
        ),
        "has_download": has_download,
        "download_path": (
            reverse(
                "student-portal-material-download",
                kwargs={"material_id": material.id},
            )
            if has_download
            else None
        ),
    }


def _student_submission_payload(submission):
    return {
        "id": submission.id,
        "status": submission.status,
        "text_response": submission.text_response,
        "has_file": bool(submission.file),
        "filename": (
            submission.file.name.rsplit("/", 1)[-1] if submission.file else ""
        ),
        "submitted_at": (
            submission.submitted_at.isoformat() if submission.submitted_at else None
        ),
        "score": str(submission.score) if submission.score is not None else None,
        "teacher_comment": submission.teacher_comment,
        "graded_at": (
            submission.graded_at.isoformat() if submission.graded_at else None
        ),
    }


def _discussion_payload(thread):
    subject = thread.classroom.offering.subject
    return {
        "id": thread.id,
        "title": thread.title,
        "body": thread.body,
        "status": thread.status,
        "classroom": {"id": thread.classroom_id, "title": thread.classroom.title},
        "subject": {"id": subject.id, "name": subject.name, "code": subject.code},
        "published_at": thread.published_at.isoformat() if thread.published_at else None,
        "post_count": thread.posts.count(),
    }


def _assignment_payload(assignment, submission):
    subject = assignment.classroom.offering.subject
    return {
        "id": assignment.id,
        "title": assignment.title,
        "description": assignment.description,
        "instructions": assignment.instructions,
        "classroom": {
            "id": assignment.classroom_id,
            "title": assignment.classroom.title,
        },
        "subject": {
            "id": subject.id,
            "name": subject.name,
            "code": subject.code,
        },
        "due_at": assignment.due_at.isoformat() if assignment.due_at else None,
        "max_score": assignment.max_score,
        "is_open": assignment.is_open,
        "published_at": (
            assignment.published_at.isoformat() if assignment.published_at else None
        ),
        "submission": (
            _student_submission_payload(submission) if submission else None
        ),
    }


def _quiz_attempt_payload(attempt):
    return {
        "id": attempt.id,
        "score": attempt.score,
        "max_score": attempt.max_score,
        "submitted_at": (
            attempt.submitted_at.isoformat() if attempt.submitted_at else None
        ),
        "answers": [
            {
                "question": answer.question_id,
                "selected_choice": answer.selected_choice_id,
                "selected_choice_text": answer.selected_choice.text,
                "is_correct": answer.is_correct,
                "points_awarded": answer.points_awarded,
            }
            for answer in attempt.answers.all()
        ],
    }


def _quiz_payload(quiz, attempt):
    subject = quiz.classroom.offering.subject
    questions = list(quiz.questions.all())
    return {
        "id": quiz.id,
        "title": quiz.title,
        "instructions": quiz.instructions,
        "status": quiz.status,
        "classroom": {
            "id": quiz.classroom_id,
            "title": quiz.classroom.title,
        },
        "subject": {
            "id": subject.id,
            "name": subject.name,
            "code": subject.code,
        },
        "available_from": (
            quiz.available_from.isoformat() if quiz.available_from else None
        ),
        "available_until": (
            quiz.available_until.isoformat() if quiz.available_until else None
        ),
        "is_open": quiz_is_open(quiz),
        "published_at": (
            quiz.published_at.isoformat() if quiz.published_at else None
        ),
        "closed_at": quiz.closed_at.isoformat() if quiz.closed_at else None,
        "max_score": sum(question.points for question in questions),
        "question_count": len(questions),
        "questions": [
            {
                "id": question.id,
                "prompt": question.prompt,
                "points": question.points,
                "order": question.order,
                "choices": [
                    {
                        "id": choice.id,
                        "text": choice.text,
                        "order": choice.order,
                    }
                    for choice in question.choices.all()
                ],
            }
            for question in questions
        ],
        "attempt": _quiz_attempt_payload(attempt) if attempt else None,
    }


def _student_quizzes(student):
    quizzes = list(published_quizzes_for_student(student))
    attempt_map = {
        attempt.quiz_id: attempt
        for attempt in attempts_for_student(
            student,
            [quiz.id for quiz in quizzes],
        ).prefetch_related("answers__question", "answers__selected_choice")
    }
    return [
        _quiz_payload(quiz, attempt_map.get(quiz.id))
        for quiz in quizzes
    ]


def _student_assignments(student):
    assignments = list(published_assignments_for_student(student))
    submission_map = {
        submission.assignment_id: submission
        for submission in submissions_for_student(
            student,
            [assignment.id for assignment in assignments],
        )
    }
    return [
        _assignment_payload(assignment, submission_map.get(assignment.id))
        for assignment in assignments
    ]


def student_portal_payload(user):
    student = student_for_user(user)
    if student is None:
        return None
    enrolments = list(_academic_history(student))
    current_enrolment = next(
        (
            enrolment
            for enrolment in enrolments
            if enrolment.status == ClassEnrolment.Status.ACTIVE
        ),
        None,
    )
    attendance = _attendance_counts([student.id])[student.id]
    return {
        "student": _student_payload(student),
        "academic_history": [
            _enrolment_payload(enrolment) for enrolment in enrolments
        ],
        "current_enrolment": _enrolment_payload(current_enrolment),
        "subjects": [
            _subject_payload(offering)
            for offering in _student_subjects(current_enrolment)
        ],
        "timetable": _timetable_payload(current_enrolment),
        "attendance": {
            "summary": _attendance_payload(attendance),
            "recent": [
                _recent_attendance_payload(record)
                for record in _student_recent_attendance(student.id)
            ],
        },
        "results": [
            _result_payload(result) for result in _published_results(student)
        ],
        "report_cards": [
            _report_card_payload(report_card)
            for report_card in _published_report_cards(student)
        ],
        "materials": [
            _material_payload(material)
            for material in published_materials_for_student(student)
        ],
        "announcements": [
            _announcement_payload(announcement)
            for announcement in published_announcements_for_student(student)
        ],
        "discussions": [
            _discussion_payload(thread)
            for thread in published_discussions_for_student(student)
        ],
        "quizzes": _student_quizzes(student),
        "assignments": _student_assignments(student),
    }
