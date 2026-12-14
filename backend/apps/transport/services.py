from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.students.models import Student

from .models import StudentRouteAssignment, Vehicle, VehicleFuelLog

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


def _validate_route_stop(stop, route, label):
    if stop.route_id != route.id:
        raise ValidationError({label: "The selected stop does not belong to the route."})
    _validate_same_institution(stop, route.institution_id, label)
    _validate_compatible_campus(route.campus_id, stop.campus_id, label)


def assign_student_to_route(
    *,
    student,
    route,
    pickup_stop=None,
    dropoff_stop=None,
    effective_start=None,
    effective_end=None,
    actor=None,
    notes="",
):
    _validate_same_institution(student, route.institution_id, "student")
    _validate_same_institution(route, student.institution_id, "route")
    _validate_compatible_campus(student.campus_id, route.campus_id, "route")
    if student.status not in ASSIGNABLE_STUDENT_STATUSES:
        raise ValidationError({"student": "Only active or enrolled students can be assigned."})
    if route.status != route.Status.ACTIVE:
        raise ValidationError({"route": "Only active routes can be assigned."})
    if pickup_stop is not None:
        _validate_route_stop(pickup_stop, route, "pickup_stop")
    if dropoff_stop is not None:
        _validate_route_stop(dropoff_stop, route, "dropoff_stop")
    start = effective_start or timezone.localdate()
    if effective_end is not None and effective_end < start:
        raise ValidationError({"effective_end": "Effective end cannot precede the start date."})

    with transaction.atomic():
        locked_student = Student.objects.select_for_update().get(pk=student.pk)
        active_exists = StudentRouteAssignment.objects.filter(
            student=locked_student, status=StudentRouteAssignment.Status.ACTIVE
        ).exists()
        if active_exists:
            raise ValidationError(
                {"student": "The student already has an active transport assignment."}
            )
        return StudentRouteAssignment.objects.create(
            institution_id=locked_student.institution_id,
            campus_id=route.campus_id or locked_student.campus_id,
            student=locked_student,
            route=route,
            pickup_stop=pickup_stop,
            dropoff_stop=dropoff_stop,
            effective_start=start,
            effective_end=effective_end,
            notes=notes,
            created_by=actor,
            updated_by=actor,
        )


def unassign_student(*, assignment, actor=None, notes="", effective_end=None):
    if assignment.status != StudentRouteAssignment.Status.ACTIVE:
        raise ValidationError({"assignment": "Only active assignments can be unassigned."})
    end = effective_end or timezone.localdate()
    if end < assignment.effective_start:
        raise ValidationError({"effective_end": "Effective end cannot precede the start date."})
    with transaction.atomic():
        locked = StudentRouteAssignment.objects.select_for_update().get(pk=assignment.pk)
        if locked.status != StudentRouteAssignment.Status.ACTIVE:
            raise ValidationError({"assignment": "Only active assignments can be unassigned."})
        if notes:
            joined = f"{locked.notes}\n{notes}".strip()
            locked.notes = joined
        locked.status = StudentRouteAssignment.Status.CANCELLED
        locked.effective_end = end
        locked.updated_by = actor
        locked.save(
            update_fields=["status", "effective_end", "notes", "updated_by", "updated_at"]
        )
        return locked


def record_vehicle_fuel(
    *,
    vehicle,
    logged_on=None,
    odometer_reading,
    fuel_type,
    litres,
    unit_cost,
    station="",
    receipt_reference="",
    actor=None,
    notes="",
):
    log_date = logged_on or timezone.localdate()
    if log_date > timezone.localdate():
        raise ValidationError({"logged_on": "Fuel log date cannot be in the future."})
    litres = Decimal(str(litres))
    unit_cost = Decimal(str(unit_cost))
    if litres <= 0:
        raise ValidationError({"litres": "Fuel quantity must be positive."})
    if unit_cost <= 0:
        raise ValidationError({"unit_cost": "Unit cost must be positive."})
    if int(odometer_reading) < 0:
        raise ValidationError({"odometer_reading": "Odometer reading cannot be negative."})

    with transaction.atomic():
        locked_vehicle = Vehicle.objects.select_for_update().get(pk=vehicle.pk)
        latest = (
            VehicleFuelLog.objects.filter(vehicle=locked_vehicle)
            .order_by("-logged_on", "-created_at")
            .first()
        )
        if latest is not None:
            if log_date < latest.logged_on:
                raise ValidationError(
                    {
                        "logged_on": "Fuel logs must be recorded in chronological order."
                    }
                )
            if odometer_reading < latest.odometer_reading:
                raise ValidationError(
                    {
                        "odometer_reading": (
                            "Odometer reading cannot be lower than the latest fuel log."
                        )
                    }
                )
        total_cost = (litres * unit_cost).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return VehicleFuelLog.objects.create(
            institution_id=locked_vehicle.institution_id,
            campus_id=locked_vehicle.campus_id,
            vehicle=locked_vehicle,
            logged_on=log_date,
            odometer_reading=odometer_reading,
            fuel_type=fuel_type,
            litres=litres,
            unit_cost=unit_cost,
            total_cost=total_cost,
            station=station,
            receipt_reference=receipt_reference,
            notes=notes,
            created_by=actor,
            updated_by=actor,
        )


def set_vehicle_status(*, vehicle, status, actor=None, notes=""):
    allowed = {choice[0] for choice in Vehicle.Status.choices}
    if status not in allowed:
        raise ValidationError({"status": "Unknown vehicle status."})
    if notes:
        vehicle.notes = f"{vehicle.notes}\n{notes}".strip()
    vehicle.status = status
    vehicle.updated_by = actor
    vehicle.save(update_fields=["status", "notes", "updated_by", "updated_at"])
    return vehicle
