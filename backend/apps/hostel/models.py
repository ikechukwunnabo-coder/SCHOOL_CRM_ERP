from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import AuditableModel, InstitutionScopedModel


class Hostel(InstitutionScopedModel, AuditableModel):
    class GenderPolicy(models.TextChoices):
        ANY = "any", "Any"
        MALE = "male", "Male"
        FEMALE = "female", "Female"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="hostels",
        null=True,
        blank=True,
    )
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    location = models.CharField(max_length=200, blank=True)
    gender_policy = models.CharField(
        max_length=20, choices=GenderPolicy.choices, default=GenderPolicy.ANY
    )
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "code"], name="uq_hostel_institution_code"
            )
        ]
        indexes = [models.Index(fields=["institution", "campus", "is_active"])]

    def __str__(self):
        return f"{self.code} - {self.name}"


class HostelRoom(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        MAINTENANCE = "maintenance", "Maintenance"
        INACTIVE = "inactive", "Inactive"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="hostel_rooms",
        null=True,
        blank=True,
    )
    hostel = models.ForeignKey(Hostel, on_delete=models.CASCADE, related_name="rooms")
    room_number = models.CharField(max_length=40)
    room_type = models.CharField(max_length=60, blank=True)
    gender_policy = models.CharField(
        max_length=20,
        choices=Hostel.GenderPolicy.choices,
        default=Hostel.GenderPolicy.ANY,
    )
    capacity = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["hostel__code", "room_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["hostel", "room_number"], name="uq_hostel_room_number"
            )
        ]
        indexes = [models.Index(fields=["institution", "campus", "status"])]

    def __str__(self):
        return f"{self.hostel.code} - {self.room_number}"


class HostelBed(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        OCCUPIED = "occupied", "Occupied"
        MAINTENANCE = "maintenance", "Maintenance"
        RESERVED = "reserved", "Reserved"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="hostel_beds",
        null=True,
        blank=True,
    )
    room = models.ForeignKey(HostelRoom, on_delete=models.CASCADE, related_name="beds")
    bed_label = models.CharField(max_length=40)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.AVAILABLE
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["room__hostel__code", "room__room_number", "bed_label"]
        constraints = [
            models.UniqueConstraint(
                fields=["room", "bed_label"], name="uq_hostel_room_bed_label"
            )
        ]
        indexes = [models.Index(fields=["institution", "campus", "status"])]

    def __str__(self):
        return f"{self.room.room_number} - {self.bed_label}"


class HostelWarden(InstitutionScopedModel, AuditableModel):
    class Role(models.TextChoices):
        WARDEN = "warden", "Warden"
        ASSISTANT = "assistant", "Assistant Warden"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="hostel_wardens",
        null=True,
        blank=True,
    )
    hostel = models.ForeignKey(Hostel, on_delete=models.CASCADE, related_name="wardens")
    employee = models.ForeignKey(
        "app_employees.Employee",
        on_delete=models.PROTECT,
        related_name="hostel_warden_records",
    )
    role = models.CharField(max_length=20, choices=Role.choices)
    effective_start = models.DateField(default=timezone.localdate)
    effective_end = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["hostel__code", "employee__employee_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["hostel", "employee", "role"],
                condition=Q(is_active=True),
                name="uq_hostel_active_warden_assignment",
            )
        ]

    def __str__(self):
        return f"{self.hostel.code} - {self.employee}"


class HostelOccupancy(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CHECKED_OUT = "checked_out", "Checked Out"
        CANCELLED = "cancelled", "Cancelled"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="hostel_occupancies",
        null=True,
        blank=True,
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="hostel_occupancies",
    )
    bed = models.ForeignKey(
        HostelBed, on_delete=models.PROTECT, related_name="occupancies"
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    check_in_at = models.DateTimeField(default=timezone.now)
    check_out_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-check_in_at", "student__admission_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["student"],
                condition=Q(status="active"),
                name="uq_hostel_active_student_occupancy",
            ),
            models.UniqueConstraint(
                fields=["bed"],
                condition=Q(status="active"),
                name="uq_hostel_active_bed_occupancy",
            ),
        ]
        indexes = [models.Index(fields=["institution", "campus", "status"])]

    def __str__(self):
        return f"{self.student.admission_number} - {self.bed}"


class HostelIncident(InstitutionScopedModel, AuditableModel):
    class IncidentType(models.TextChoices):
        DISCIPLINE = "discipline", "Discipline"
        SAFETY = "safety", "Safety"
        MAINTENANCE = "maintenance", "Maintenance"
        MEDICAL = "medical", "Medical"
        SECURITY = "security", "Security"
        OTHER = "other", "Other"

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        INVESTIGATING = "investigating", "Investigating"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="hostel_incidents",
        null=True,
        blank=True,
    )
    hostel = models.ForeignKey(
        Hostel, on_delete=models.PROTECT, related_name="incidents"
    )
    room = models.ForeignKey(
        HostelRoom,
        on_delete=models.SET_NULL,
        related_name="incidents",
        null=True,
        blank=True,
    )
    bed = models.ForeignKey(
        HostelBed,
        on_delete=models.SET_NULL,
        related_name="incidents",
        null=True,
        blank=True,
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.SET_NULL,
        related_name="hostel_incidents",
        null=True,
        blank=True,
    )
    incident_type = models.CharField(max_length=20, choices=IncidentType.choices)
    severity = models.CharField(
        max_length=20, choices=Severity.choices, default=Severity.MEDIUM
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN
    )
    description = models.TextField()
    action_taken = models.TextField(blank=True)
    reported_at = models.DateTimeField(default=timezone.now)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="reported_hostel_incidents",
        null=True,
        blank=True,
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="resolved_hostel_incidents",
        null=True,
        blank=True,
    )
    closed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-reported_at", "-created_at"]
        indexes = [
            models.Index(fields=["institution", "campus", "status", "reported_at"])
        ]

    def __str__(self):
        return f"{self.hostel.code}: {self.incident_type} ({self.status})"


class HostelAttendance(InstitutionScopedModel, AuditableModel):
    class Period(models.TextChoices):
        MORNING = "morning", "Morning"
        AFTERNOON = "afternoon", "Afternoon"
        EVENING = "evening", "Evening"
        NIGHT = "night", "Night"

    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        ABSENT = "absent", "Absent"
        LATE = "late", "Late"
        EXCUSED = "excused", "Excused"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="hostel_attendance_records",
        null=True,
        blank=True,
    )
    hostel = models.ForeignKey(
        Hostel, on_delete=models.PROTECT, related_name="attendance_records"
    )
    occupancy = models.ForeignKey(
        HostelOccupancy,
        on_delete=models.PROTECT,
        related_name="attendance_records",
    )
    attendance_date = models.DateField(default=timezone.localdate)
    period = models.CharField(max_length=20, choices=Period.choices)
    status = models.CharField(max_length=20, choices=Status.choices)
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="marked_hostel_attendance",
        null=True,
        blank=True,
    )
    marked_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-attendance_date", "period", "occupancy__student__admission_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["occupancy", "attendance_date", "period"],
                name="uq_hostel_attendance_occupancy_date_period",
            )
        ]
        indexes = [
            models.Index(fields=["institution", "campus", "attendance_date", "status"])
        ]

    def __str__(self):
        return (
            f"{self.occupancy.student.admission_number}: "
            f"{self.attendance_date} {self.period} ({self.status})"
        )


class HostelRoommatePreference(InstitutionScopedModel, AuditableModel):
    class PreferenceType(models.TextChoices):
        PREFER = "prefer", "Prefer"
        AVOID = "avoid", "Avoid"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="hostel_roommate_preferences",
        null=True,
        blank=True,
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="hostel_roommate_preferences",
    )
    preferred_student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="hostel_roommate_preference_targets",
    )
    preference_type = models.CharField(
        max_length=20,
        choices=PreferenceType.choices,
        default=PreferenceType.PREFER,
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["student__admission_number", "preferred_student__admission_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "preferred_student"],
                name="uq_hostel_roommate_preference_pair",
            ),
            models.CheckConstraint(
                condition=~Q(student=models.F("preferred_student")),
                name="ck_hostel_roommate_preference_not_self",
            ),
        ]
        indexes = [models.Index(fields=["institution", "campus", "status"])]

    def __str__(self):
        return (
            f"{self.student.admission_number} {self.preference_type} "
            f"{self.preferred_student.admission_number}"
        )
