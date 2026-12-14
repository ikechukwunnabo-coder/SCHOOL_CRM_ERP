from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import AuditableModel, InstitutionScopedModel


class Vehicle(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        MAINTENANCE = "maintenance", "Maintenance"
        INACTIVE = "inactive", "Inactive"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="transport_vehicles",
        null=True,
        blank=True,
    )
    registration_number = models.CharField(max_length=40)
    make = models.CharField(max_length=80, blank=True)
    vehicle_model = models.CharField(max_length=80, blank=True)
    capacity = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    insurance_expires_on = models.DateField(null=True, blank=True)
    warranty_expires_on = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["registration_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "registration_number"],
                name="uq_transport_vehicle_registration",
            )
        ]
        indexes = [models.Index(fields=["institution", "campus", "status"])]

    def __str__(self):
        return self.registration_number


class VehicleFuelLog(InstitutionScopedModel, AuditableModel):
    class FuelType(models.TextChoices):
        DIESEL = "diesel", "Diesel"
        PETROL = "petrol", "Petrol"
        ELECTRIC = "electric", "Electric"
        OTHER = "other", "Other"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="transport_fuel_logs",
        null=True,
        blank=True,
    )
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.PROTECT, related_name="fuel_logs"
    )
    logged_on = models.DateField(default=timezone.localdate)
    odometer_reading = models.PositiveIntegerField()
    fuel_type = models.CharField(max_length=20, choices=FuelType.choices)
    litres = models.DecimalField(max_digits=10, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2)
    total_cost = models.DecimalField(max_digits=14, decimal_places=2, editable=False)
    station = models.CharField(max_length=150, blank=True)
    receipt_reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-logged_on", "-created_at"]
        indexes = [
            models.Index(fields=["institution", "campus", "vehicle", "logged_on"])
        ]

    def __str__(self):
        return f"{self.vehicle.registration_number} - {self.logged_on}"


class TransportStaff(InstitutionScopedModel, AuditableModel):
    class StaffType(models.TextChoices):
        DRIVER = "driver", "Driver"
        ATTENDANT = "attendant", "Attendant"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="transport_staff",
        null=True,
        blank=True,
    )
    employee = models.ForeignKey(
        "app_employees.Employee",
        on_delete=models.PROTECT,
        related_name="transport_staff_records",
    )
    staff_type = models.CharField(max_length=20, choices=StaffType.choices)
    license_number = models.CharField(max_length=60, blank=True)
    license_expires_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["employee__employee_number", "staff_type"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "employee", "staff_type"],
                name="uq_transport_staff_employee_type",
            )
        ]
        indexes = [models.Index(fields=["institution", "campus", "is_active"])]

    def __str__(self):
        return f"{self.employee} ({self.staff_type})"


class Route(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="transport_routes",
        null=True,
        blank=True,
    )
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    origin = models.CharField(max_length=150, blank=True)
    destination = models.CharField(max_length=150, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "code"], name="uq_transport_route_code"
            )
        ]
        indexes = [models.Index(fields=["institution", "campus", "status"])]

    def __str__(self):
        return f"{self.code} - {self.name}"


class RouteStop(InstitutionScopedModel, AuditableModel):
    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="transport_route_stops",
        null=True,
        blank=True,
    )
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="stops")
    name = models.CharField(max_length=150)
    sequence = models.PositiveIntegerField()
    pickup_allowed = models.BooleanField(default=True)
    dropoff_allowed = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["route__code", "sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["route", "sequence"], name="uq_transport_route_stop_sequence"
            )
        ]

    def __str__(self):
        return f"{self.route.code} - {self.sequence}: {self.name}"


class StudentRouteAssignment(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="transport_student_assignments",
        null=True,
        blank=True,
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="transport_assignments",
    )
    route = models.ForeignKey(
        Route, on_delete=models.PROTECT, related_name="student_assignments"
    )
    pickup_stop = models.ForeignKey(
        RouteStop,
        on_delete=models.SET_NULL,
        related_name="pickup_assignments",
        null=True,
        blank=True,
    )
    dropoff_stop = models.ForeignKey(
        RouteStop,
        on_delete=models.SET_NULL,
        related_name="dropoff_assignments",
        null=True,
        blank=True,
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    effective_start = models.DateField(default=timezone.localdate)
    effective_end = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-effective_start", "student__admission_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["student"],
                condition=Q(status="active"),
                name="uq_transport_active_student_assignment",
            )
        ]
        indexes = [models.Index(fields=["institution", "campus", "status"])]

    def __str__(self):
        return f"{self.student.admission_number} - {self.route.code}"
