from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F, Sum
from django.utils import timezone

from apps.core.models import AuditableModel, InstitutionScopedModel


class MaintenanceRequest(InstitutionScopedModel, AuditableModel):
    class Source(models.TextChoices):
        MANUAL = "manual", "Manual"
        ASSET = "asset", "Asset"
        VEHICLE = "vehicle", "Vehicle"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        APPROVED = "approved", "Approved"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="maintenance_requests",
        null=True,
        blank=True,
    )
    source = models.CharField(
        max_length=20, choices=Source.choices, default=Source.MANUAL
    )
    asset = models.ForeignKey(
        "asset_management.Asset",
        on_delete=models.PROTECT,
        related_name="maintenance_requests",
        null=True,
        blank=True,
    )
    vehicle = models.ForeignKey(
        "transport.Vehicle",
        on_delete=models.PROTECT,
        related_name="maintenance_requests",
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    priority = models.CharField(
        max_length=20, choices=Priority.choices, default=Priority.MEDIUM
    )
    location = models.CharField(max_length=200, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="maintenance_requests",
        null=True,
        blank=True,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at", "title"]
        indexes = [models.Index(fields=["institution", "campus", "status"])]

    def __str__(self):
        return f"{self.title} ({self.status})"


class WorkOrder(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ASSIGNED = "assigned", "Assigned"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="maintenance_work_orders",
        null=True,
        blank=True,
    )
    request = models.OneToOneField(
        MaintenanceRequest, on_delete=models.PROTECT, related_name="work_order"
    )
    asset = models.ForeignKey(
        "asset_management.Asset",
        on_delete=models.PROTECT,
        related_name="maintenance_work_orders",
        null=True,
        blank=True,
    )
    vehicle = models.ForeignKey(
        "transport.Vehicle",
        on_delete=models.PROTECT,
        related_name="maintenance_work_orders",
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200)
    assigned_to = models.ForeignKey(
        "app_employees.Employee",
        on_delete=models.SET_NULL,
        related_name="maintenance_work_orders",
        null=True,
        blank=True,
    )
    vendor = models.CharField(max_length=150, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    scheduled_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    estimated_cost = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    actual_cost = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    journal_entry = models.ForeignKey(
        "accounting.JournalEntry",
        on_delete=models.PROTECT,
        related_name="maintenance_work_orders",
        null=True,
        blank=True,
    )
    sla_due_at = models.DateTimeField(null=True, blank=True)
    sla_reminder_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at", "title"]
        indexes = [models.Index(fields=["institution", "campus", "status"])]

    def __str__(self):
        return f"WO-{self.id} - {self.title}"

    @property
    def parts_cost(self):
        total = self.part_issues.aggregate(total=Sum(F("quantity") * F("unit_cost")))[
            "total"
        ]
        return total or Decimal("0.00")

    @property
    def sla_breached(self):
        return bool(
            self.sla_due_at
            and self.status
            in {self.Status.ASSIGNED, self.Status.IN_PROGRESS}
            and self.sla_due_at < timezone.now()
        )


class WorkOrderPartIssue(InstitutionScopedModel, AuditableModel):
    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="maintenance_part_issues",
        null=True,
        blank=True,
    )
    work_order = models.ForeignKey(
        WorkOrder, on_delete=models.PROTECT, related_name="part_issues"
    )
    item = models.ForeignKey(
        "inventory.InventoryItem",
        on_delete=models.PROTECT,
        related_name="maintenance_part_issues",
    )
    store = models.ForeignKey(
        "inventory.Store",
        on_delete=models.PROTECT,
        related_name="maintenance_part_issues",
    )
    stock_movement = models.OneToOneField(
        "inventory.StockMovement",
        on_delete=models.PROTECT,
        related_name="maintenance_part_issue",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    issued_at = models.DateTimeField(default=timezone.now)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="maintenance_part_issues",
        null=True,
        blank=True,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-issued_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="ck_maintenance_part_issue_positive_quantity",
            )
        ]
        indexes = [
            models.Index(fields=["institution", "work_order", "issued_at"]),
        ]

    def __str__(self):
        return f"{self.work_order_id}: {self.quantity} x {self.item.sku}"


class WorkOrderDispatch(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DISPATCHED = "dispatched", "Dispatched"
        ACKNOWLEDGED = "acknowledged", "Acknowledged"
        FAILED = "failed", "Failed"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="maintenance_work_order_dispatches",
        null=True,
        blank=True,
    )
    work_order = models.OneToOneField(
        WorkOrder, on_delete=models.PROTECT, related_name="dispatch"
    )
    provider = models.CharField(max_length=150)
    provider_ref = models.CharField(max_length=120, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DISPATCHED
    )
    dispatched_at = models.DateTimeField(default=timezone.now)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    delivery_attempted_at = models.DateTimeField(null=True, blank=True)
    delivery_error = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-dispatched_at", "-created_at"]
        indexes = [models.Index(fields=["institution", "status", "dispatched_at"])]

    def __str__(self):
        return f"WO-{self.work_order_id}: {self.provider}"


class WorkOrderDispatchEvent(InstitutionScopedModel, AuditableModel):
    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="maintenance_dispatch_events",
        null=True,
        blank=True,
    )
    dispatch = models.ForeignKey(
        WorkOrderDispatch,
        on_delete=models.PROTECT,
        related_name="provider_events",
    )
    provider = models.CharField(max_length=150)
    event_id = models.CharField(max_length=120)
    status = models.CharField(max_length=40)
    detail = models.TextField(blank=True)
    payload = models.JSONField(default=dict, blank=True)
    received_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-received_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "event_id"],
                name="uq_maintenance_dispatch_event_provider_event",
            )
        ]
        indexes = [
            models.Index(fields=["institution", "status", "received_at"]),
            models.Index(fields=["dispatch", "received_at"]),
        ]

    def __str__(self):
        return f"{self.provider}: {self.event_id}"


class WorkOrderUpdate(InstitutionScopedModel, AuditableModel):
    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="maintenance_work_order_updates",
        null=True,
        blank=True,
    )
    work_order = models.ForeignKey(
        WorkOrder, on_delete=models.PROTECT, related_name="updates"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="maintenance_work_order_updates",
        null=True,
        blank=True,
    )
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.work_order_id}: {self.from_status or '-'} -> {self.to_status}"
