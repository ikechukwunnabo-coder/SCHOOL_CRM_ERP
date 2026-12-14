from django.db import models
from django.utils import timezone

from apps.core.models import AuditableModel, InstitutionScopedModel, TimeStampedModel
from apps.core.storage import private_document_storage


class LibraryCategory(InstitutionScopedModel, AuditableModel):
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "code"], name="uq_library_category_code"
            )
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class Book(InstitutionScopedModel, AuditableModel):
    category = models.ForeignKey(
        LibraryCategory,
        on_delete=models.SET_NULL,
        related_name="books",
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=250)
    isbn = models.CharField(max_length=30, blank=True)
    author = models.CharField(max_length=180, blank=True)
    publisher = models.CharField(max_length=180, blank=True)
    subject = models.CharField(max_length=120, blank=True)
    edition = models.CharField(max_length=60, blank=True)
    language = models.CharField(max_length=40, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["title", "author"]
        indexes = [
            models.Index(fields=["institution", "title"]),
        ]

    def __str__(self):
        return f"{self.title} - {self.author}"


class BookCopy(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        ISSUED = "issued", "Issued"
        RESERVED = "reserved", "Reserved"
        LOST = "lost", "Lost"
        DAMAGED = "damaged", "Damaged"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="library_book_copies",
        null=True,
        blank=True,
    )
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="copies")
    barcode = models.CharField(max_length=80)
    accession_number = models.CharField(max_length=80, blank=True)
    shelf_location = models.CharField(max_length=120, blank=True)
    acquisition_date = models.DateField(null=True, blank=True)
    acquisition_cost = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.AVAILABLE
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["barcode"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "barcode"], name="uq_library_copy_barcode"
            )
        ]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
        ]

    def __str__(self):
        return f"{self.barcode} - {self.book.title}"


class LibraryMember(InstitutionScopedModel, AuditableModel):
    class MemberType(models.TextChoices):
        STUDENT = "student", "Student"
        TEACHER = "teacher", "Teacher"
        STAFF = "staff", "Staff"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="library_members",
        null=True,
        blank=True,
    )
    user = models.OneToOneField(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="library_member",
    )
    member_code = models.CharField(max_length=60)
    member_type = models.CharField(max_length=20, choices=MemberType.choices)
    max_books = models.PositiveIntegerField(default=3)
    joined_at = models.DateField(default=timezone.localdate)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["member_code"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "member_code"], name="uq_library_member_code"
            )
        ]

    def __str__(self):
        return f"{self.member_code} - {self.user}"


class BookLoan(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        RETURNED = "returned", "Returned"
        OVERDUE = "overdue", "Overdue"
        LOST = "lost", "Lost"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="library_loans",
        null=True,
        blank=True,
    )
    copy = models.ForeignKey(
        BookCopy,
        on_delete=models.PROTECT,
        related_name="loans",
    )
    member = models.ForeignKey(
        LibraryMember,
        on_delete=models.PROTECT,
        related_name="loans",
    )
    issued_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="issued_library_loans",
        null=True,
        blank=True,
    )
    issued_at = models.DateTimeField(default=timezone.now)
    due_at = models.DateTimeField()
    returned_at = models.DateTimeField(null=True, blank=True)
    renewal_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-issued_at"]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
        ]

    def __str__(self):
        return f"{self.copy.barcode} -> {self.member.member_code}"

    @property
    def is_overdue(self):
        return self.returned_at is None and timezone.now() > self.due_at


class BookReservation(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        FULFILLED = "fulfilled", "Fulfilled"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="library_reservations",
        null=True,
        blank=True,
    )
    book = models.ForeignKey(
        Book,
        on_delete=models.PROTECT,
        related_name="reservations",
    )
    member = models.ForeignKey(
        LibraryMember,
        on_delete=models.PROTECT,
        related_name="reservations",
    )
    reserved_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    fulfilled_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-reserved_at"]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
        ]

    def __str__(self):
        return f"{self.book.title} for {self.member.member_code}"


class LibraryFine(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        OUTSTANDING = "outstanding", "Outstanding"
        PAID = "paid", "Paid"
        WAIVED = "waived", "Waived"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="library_fines",
        null=True,
        blank=True,
    )
    loan = models.ForeignKey(
        BookLoan,
        on_delete=models.PROTECT,
        related_name="fines",
    )
    member = models.ForeignKey(
        LibraryMember,
        on_delete=models.PROTECT,
        related_name="fines",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    reason = models.CharField(max_length=200)
    assessed_at = models.DateTimeField(default=timezone.now)
    paid_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OUTSTANDING
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-assessed_at"]

    def __str__(self):
        return f"{self.member.member_code}: {self.amount}"


class CatalogueImportBatch(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"
        PARTIAL = "partial", "Partial"
        FAILED = "failed", "Failed"

    source = models.CharField(max_length=120)
    rows = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.COMPLETED
    )
    total_rows = models.PositiveIntegerField(default=0)
    imported_books = models.PositiveIntegerField(default=0)
    imported_copies = models.PositiveIntegerField(default=0)
    failed_rows = models.PositiveIntegerField(default=0)
    error_log = models.JSONField(default=list, blank=True)
    completed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-completed_at"]

    def __str__(self):
        return f"{self.source}: {self.imported_books} books"


class DigitalResource(InstitutionScopedModel, AuditableModel):
    class ResourceType(models.TextChoices):
        EBOOK = "ebook", "E-book"
        JOURNAL = "journal", "Journal"
        VIDEO = "video", "Video"
        AUDIO = "audio", "Audio"
        DATABASE = "database", "Database"
        OTHER = "other", "Other"

    class AccessLevel(models.TextChoices):
        INSTITUTION = "institution", "Institution"
        PUBLIC = "public", "Public"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="digital_resources",
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=250)
    description = models.TextField(blank=True)
    resource_type = models.CharField(
        max_length=20,
        choices=ResourceType.choices,
        default=ResourceType.OTHER,
    )
    access_level = models.CharField(
        max_length=20,
        choices=AccessLevel.choices,
        default=AccessLevel.INSTITUTION,
    )
    file = models.FileField(
        upload_to="library/digital-resources/",
        storage=private_document_storage,
        max_length=500,
        blank=True,
    )
    external_url = models.URLField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["title"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(file__gt="") | models.Q(external_url__gt=""),
                name="ck_library_digital_resource_has_source",
            )
        ]
        indexes = [
            models.Index(fields=["institution", "access_level", "is_active"]),
        ]

    def __str__(self):
        return self.title


class LibraryNotificationEvent(TimeStampedModel):
    provider = models.CharField(max_length=40)
    event_id = models.CharField(max_length=120)
    notification = models.ForeignKey(
        "notifications.Notification",
        on_delete=models.SET_NULL,
        related_name="library_delivery_events",
        null=True,
        blank=True,
    )
    status = models.CharField(max_length=40)
    detail = models.TextField(blank=True)
    payload = models.JSONField(default=dict, blank=True)
    received_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-received_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "event_id"],
                name="uq_library_notification_event_provider_event",
            )
        ]
        indexes = [
            models.Index(fields=["provider", "status", "received_at"]),
        ]

    def __str__(self):
        return f"{self.provider}: {self.event_id}"
