from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.students.models import Student

from .models import (
    HostelAttendance,
    HostelBed,
    HostelIncident,
    HostelOccupancy,
    HostelRoommatePreference,
)

ASSIGNABLE_STUDENT_STATUSES = {
    Student.LifecycleStatus.ACTIVE,
    Student.LifecycleStatus.ENROLLED,
}


def _validate_same_institution(related, institution_id, label):
    if related.institution_id != institution_id:
        raise ValidationError(
            {label: f"The selected {label.replace('_', ' ')} is outside the institution scope."}
        )


def _validate_compatible_campus(first_campus_id, second_campus_id, label):
    if first_campus_id and second_campus_id and first_campus_id != second_campus_id:
        raise ValidationError(
            {label: f"The selected {label.replace('_', ' ')} is outside the campus scope."}
        )


def _validate_gender_policy(policy, student, label):
    if policy == "any":
        return
    if student.gender != policy:
        raise ValidationError(
            {label: f"The student does not meet the {label.replace('_', ' ')} policy."}
        )


def allocate_bed(*, student, bed, actor=None, notes=""):
    room = bed.room
    hostel = room.hostel
    _validate_same_institution(student, bed.institution_id, "student")
    _validate_same_institution(bed, student.institution_id, "bed")
    _validate_same_institution(room, student.institution_id, "room")
    _validate_same_institution(hostel, student.institution_id, "hostel")
    _validate_compatible_campus(student.campus_id, bed.campus_id, "bed")
    _validate_compatible_campus(bed.campus_id, room.campus_id, "room")
    _validate_compatible_campus(room.campus_id, hostel.campus_id, "hostel")
    if student.status not in ASSIGNABLE_STUDENT_STATUSES:
        raise ValidationError({"student": "Only active or enrolled students can be allocated."})
    if not hostel.is_active:
        raise ValidationError({"hostel": "The hostel is inactive."})
    if room.status != room.Status.ACTIVE:
        raise ValidationError({"room": "The room is not active."})
    if bed.status != bed.Status.AVAILABLE:
        raise ValidationError({"bed": "The bed is not available."})
    policy = room.gender_policy if room.gender_policy != "any" else hostel.gender_policy
    _validate_gender_policy(policy, student, "room")

    with transaction.atomic():
        locked_bed = HostelBed.objects.select_for_update().get(pk=bed.pk)
        locked_student = Student.objects.select_for_update().get(pk=student.pk)
        student_occupied = HostelOccupancy.objects.filter(
            student=locked_student, status=HostelOccupancy.Status.ACTIVE
        ).exists()
        if student_occupied:
            raise ValidationError(
                {"student": "The student already has an active hostel occupancy."}
            )
        bed_occupied = HostelOccupancy.objects.filter(
            bed=locked_bed, status=HostelOccupancy.Status.ACTIVE
        ).exists()
        if bed_occupied:
            raise ValidationError({"bed": "The bed is already occupied."})
        room_count = HostelOccupancy.objects.filter(
            bed__room=room, status=HostelOccupancy.Status.ACTIVE
        ).count()
        if room_count >= room.capacity:
            raise ValidationError({"room": "The room has no remaining capacity."})
        locked_bed.status = HostelBed.Status.OCCUPIED
        locked_bed.updated_by = actor
        locked_bed.save(update_fields=["status", "updated_by", "updated_at"])
        return HostelOccupancy.objects.create(
            institution_id=locked_student.institution_id,
            campus_id=locked_bed.campus_id or locked_student.campus_id,
            student=locked_student,
            bed=locked_bed,
            notes=notes,
            created_by=actor,
            updated_by=actor,
        )


def check_out(*, occupancy, actor=None, notes=""):
    if occupancy.status != HostelOccupancy.Status.ACTIVE:
        raise ValidationError({"occupancy": "Only active occupancies can be checked out."})
    with transaction.atomic():
        locked = HostelOccupancy.objects.select_for_update().get(pk=occupancy.pk)
        if locked.status != HostelOccupancy.Status.ACTIVE:
            raise ValidationError({"occupancy": "Only active occupancies can be checked out."})
        if notes:
            locked.notes = f"{locked.notes}\n{notes}".strip()
        locked.status = HostelOccupancy.Status.CHECKED_OUT
        locked.check_out_at = timezone.now()
        locked.updated_by = actor
        locked.save(
            update_fields=["status", "check_out_at", "notes", "updated_by", "updated_at"]
        )
        bed = HostelBed.objects.select_for_update().get(pk=locked.bed_id)
        bed.status = HostelBed.Status.AVAILABLE
        bed.updated_by = actor
        bed.save(update_fields=["status", "updated_by", "updated_at"])
        return locked


def set_bed_status(*, bed, status, actor=None, notes=""):
    allowed = {choice[0] for choice in HostelBed.Status.choices}
    if status not in allowed:
        raise ValidationError({"status": "Unknown bed status."})
    if status == HostelBed.Status.OCCUPIED:
        raise ValidationError({"status": "Use bed allocation to occupy a bed."})
    if HostelOccupancy.objects.filter(
        bed=bed, status=HostelOccupancy.Status.ACTIVE
    ).exists():
        raise ValidationError({"bed": "An active occupancy exists for this bed."})
    if notes:
        bed.notes = f"{bed.notes}\n{notes}".strip()
    bed.status = status
    bed.updated_by = actor
    bed.save(update_fields=["status", "notes", "updated_by", "updated_at"])
    return bed


def _validate_incident_links(*, hostel, room=None, bed=None, student=None):
    for label, related in (
        ("room", room),
        ("bed", bed),
        ("student", student),
    ):
        if related is None:
            continue
        _validate_same_institution(related, hostel.institution_id, label)
        _validate_compatible_campus(hostel.campus_id, related.campus_id, label)
    if room is not None and room.hostel_id != hostel.id:
        raise ValidationError({"room": "The room does not belong to the selected hostel."})
    if bed is not None:
        if room is not None and bed.room_id != room.id:
            raise ValidationError({"bed": "The bed does not belong to the selected room."})
        if bed.room.hostel_id != hostel.id:
            raise ValidationError({"bed": "The bed does not belong to the selected hostel."})


def report_incident(
    *,
    hostel,
    incident_type,
    description,
    severity=HostelIncident.Severity.MEDIUM,
    room=None,
    bed=None,
    student=None,
    reported_at=None,
    action_taken="",
    notes="",
    actor=None,
):
    if not description or not description.strip():
        raise ValidationError({"description": "Description is required."})
    if incident_type not in {choice[0] for choice in HostelIncident.IncidentType.choices}:
        raise ValidationError({"incident_type": "Unknown incident type."})
    if severity not in {choice[0] for choice in HostelIncident.Severity.choices}:
        raise ValidationError({"severity": "Unknown incident severity."})
    _validate_incident_links(hostel=hostel, room=room, bed=bed, student=student)
    if bed is not None and room is None:
        room = bed.room
    return HostelIncident.objects.create(
        institution_id=hostel.institution_id,
        campus_id=hostel.campus_id,
        hostel=hostel,
        room=room,
        bed=bed,
        student=student,
        incident_type=incident_type,
        severity=severity,
        status=HostelIncident.Status.OPEN,
        description=description.strip(),
        action_taken=(action_taken or "").strip(),
        notes=(notes or "").strip(),
        reported_at=reported_at or timezone.now(),
        reported_by=actor,
        created_by=actor,
        updated_by=actor,
    )


def update_incident_status(
    *,
    incident,
    status,
    actor=None,
    notes="",
    action_taken="",
):
    allowed = {choice[0] for choice in HostelIncident.Status.choices}
    if status not in allowed:
        raise ValidationError({"status": "Unknown incident status."})
    transitions = {
        HostelIncident.Status.OPEN: {
            HostelIncident.Status.INVESTIGATING,
            HostelIncident.Status.RESOLVED,
            HostelIncident.Status.CLOSED,
        },
        HostelIncident.Status.INVESTIGATING: {
            HostelIncident.Status.RESOLVED,
            HostelIncident.Status.CLOSED,
        },
        HostelIncident.Status.RESOLVED: {HostelIncident.Status.CLOSED},
        HostelIncident.Status.CLOSED: set(),
    }
    with transaction.atomic():
        locked = HostelIncident.objects.select_for_update().get(pk=incident.pk)
        if status == locked.status:
            return locked
        if status not in transitions.get(locked.status, set()):
            raise ValidationError(
                {
                    "status": (
                        f"Cannot transition incident from {locked.status} to {status}."
                    )
                }
            )
        if notes:
            locked.notes = (
                f"{locked.notes}\n{notes}".strip() if locked.notes else notes
            )
        if action_taken:
            locked.action_taken = (
                f"{locked.action_taken}\n{action_taken}".strip()
                if locked.action_taken
                else action_taken
            )
        locked.status = status
        if status == HostelIncident.Status.RESOLVED:
            locked.resolved_at = timezone.now()
            locked.resolved_by = actor
        if status == HostelIncident.Status.CLOSED:
            locked.closed_at = timezone.now()
            if locked.resolved_at is None:
                locked.resolved_at = locked.closed_at
                locked.resolved_by = locked.resolved_by or actor
        locked.updated_by = actor
        locked.save(
            update_fields=[
                "status",
                "notes",
                "action_taken",
                "resolved_at",
                "resolved_by",
                "closed_at",
                "updated_by",
                "updated_at",
            ]
        )
        return locked


def record_hostel_attendance(
    *,
    occupancy,
    attendance_date,
    period,
    status,
    notes="",
    actor=None,
):
    if attendance_date > timezone.localdate():
        raise ValidationError(
            {"attendance_date": "Attendance cannot be recorded for a future date."}
        )
    if period not in {choice[0] for choice in HostelAttendance.Period.choices}:
        raise ValidationError({"period": "Unknown attendance period."})
    if status not in {choice[0] for choice in HostelAttendance.Status.choices}:
        raise ValidationError({"status": "Unknown attendance status."})
    if occupancy.status != HostelOccupancy.Status.ACTIVE:
        raise ValidationError(
            {"occupancy": "Attendance can only be recorded for active occupancies."}
        )
    if HostelAttendance.objects.filter(
        occupancy=occupancy,
        attendance_date=attendance_date,
        period=period,
    ).exists():
        raise ValidationError(
            {"occupancy": "Attendance is already recorded for this occupancy, date, and period."}
        )
    hostel = occupancy.bed.room.hostel
    return HostelAttendance.objects.create(
        institution_id=occupancy.institution_id,
        campus_id=occupancy.campus_id or hostel.campus_id,
        hostel=hostel,
        occupancy=occupancy,
        attendance_date=attendance_date,
        period=period,
        status=status,
        marked_by=actor,
        marked_at=timezone.now(),
        notes=(notes or "").strip(),
        created_by=actor,
        updated_by=actor,
    )


def update_hostel_attendance(
    *,
    attendance,
    status,
    notes="",
    actor=None,
):
    if status not in {choice[0] for choice in HostelAttendance.Status.choices}:
        raise ValidationError({"status": "Unknown attendance status."})
    with transaction.atomic():
        locked = HostelAttendance.objects.select_for_update().get(pk=attendance.pk)
        if notes:
            locked.notes = (
                f"{locked.notes}\n{notes}".strip() if locked.notes else notes
            )
        locked.status = status
        locked.marked_by = actor
        locked.marked_at = timezone.now()
        locked.updated_by = actor
        locked.save(
            update_fields=[
                "status",
                "notes",
                "marked_by",
                "marked_at",
                "updated_by",
                "updated_at",
            ]
        )
        return locked


def set_roommate_preference(
    *,
    student,
    preferred_student,
    preference_type=HostelRoommatePreference.PreferenceType.PREFER,
    status=HostelRoommatePreference.Status.ACTIVE,
    notes="",
    actor=None,
):
    if student.pk == preferred_student.pk:
        raise ValidationError(
            {"preferred_student": "A student cannot be their own roommate preference."}
        )
    if preference_type not in {
        choice[0] for choice in HostelRoommatePreference.PreferenceType.choices
    }:
        raise ValidationError({"preference_type": "Unknown preference type."})
    if status not in {choice[0] for choice in HostelRoommatePreference.Status.choices}:
        raise ValidationError({"status": "Unknown preference status."})
    for label, related in (
        ("student", student),
        ("preferred_student", preferred_student),
    ):
        if related.status not in ASSIGNABLE_STUDENT_STATUSES:
            raise ValidationError(
                {label: "Only active or enrolled students can have roommate preferences."}
            )
    _validate_same_institution(preferred_student, student.institution_id, "preferred_student")
    _validate_compatible_campus(student.campus_id, preferred_student.campus_id, "preferred_student")

    defaults = {
        "institution_id": student.institution_id,
        "campus_id": student.campus_id,
        "preference_type": preference_type,
        "status": status,
        "notes": (notes or "").strip(),
        "updated_by": actor,
    }
    preference, created = HostelRoommatePreference.objects.update_or_create(
        student=student,
        preferred_student=preferred_student,
        defaults=defaults,
    )
    if created:
        preference.created_by = actor
        preference.save(update_fields=["created_by", "updated_at"])
    return preference


def suggest_roommates(*, student, limit=10):
    candidates = Student.objects.filter(
        institution_id=student.institution_id,
        status__in=ASSIGNABLE_STUDENT_STATUSES,
    ).exclude(pk=student.pk)
    if student.campus_id:
        candidates = candidates.filter(
            Q(campus_id=student.campus_id) | Q(campus_id__isnull=True)
        )
    occupancy = (
        HostelOccupancy.objects.filter(student=student, status=HostelOccupancy.Status.ACTIVE)
        .select_related("bed__room__hostel")
        .first()
    )
    if occupancy:
        candidates = candidates.filter(
            hostel_occupancies__status=HostelOccupancy.Status.ACTIVE,
            hostel_occupancies__bed__room__hostel=occupancy.bed.room.hostel,
        ).distinct()

    preferred_ids = set(
        HostelRoommatePreference.objects.filter(
            student=student,
            preference_type=HostelRoommatePreference.PreferenceType.PREFER,
            status=HostelRoommatePreference.Status.ACTIVE,
        ).values_list("preferred_student_id", flat=True)
    )
    preferred_ids.update(
        HostelRoommatePreference.objects.filter(
            preferred_student=student,
            preference_type=HostelRoommatePreference.PreferenceType.PREFER,
            status=HostelRoommatePreference.Status.ACTIVE,
        ).values_list("student_id", flat=True)
    )
    avoided_ids = set(
        HostelRoommatePreference.objects.filter(
            student=student,
            preference_type=HostelRoommatePreference.PreferenceType.AVOID,
            status=HostelRoommatePreference.Status.ACTIVE,
        ).values_list("preferred_student_id", flat=True)
    )
    avoided_ids.update(
        HostelRoommatePreference.objects.filter(
            preferred_student=student,
            preference_type=HostelRoommatePreference.PreferenceType.AVOID,
            status=HostelRoommatePreference.Status.ACTIVE,
        ).values_list("student_id", flat=True)
    )

    suggestions = []
    for candidate in candidates.select_related("campus").order_by("admission_number"):
        if candidate.pk in avoided_ids:
            continue
        preferred = candidate.pk in preferred_ids
        suggestions.append(
            {
                "id": str(candidate.pk),
                "admission_number": candidate.admission_number,
                "name": str(candidate),
                "preferred": preferred,
                "reason": "mutual preference" if preferred else "no active avoidance",
            }
        )
    suggestions.sort(key=lambda item: (not item["preferred"], item["admission_number"]))
    return suggestions[:limit]
