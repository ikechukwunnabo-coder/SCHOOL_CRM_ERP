from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import AuditableModel, InstitutionScopedModel


class AssetCategory(InstitutionScopedModel, AuditableModel):
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "code"], name="uq_asset_category_code"
            )
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class Asset(InstitutionScopedModel, AuditableModel):
    class DepreciationMethod(models.TextChoices):
        NONE = "none", "None"
        STRAIGHT_LINE = "straight_line", "Straight Line"

    class Status(models.TextChoices):
        IN_STORE = "in_store", "In Store"
        IN_USE = "in_use", "In Use"
        IN_REPAIR = "in_repair", "In Repair"
        RETURNED_TO_SUPPLIER = "returned_to_supplier", "Returned to Supplier"
        DISPOSED = "disposed", "Disposed"
        LOST = "lost", "Lost"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="assets",
        null=True,
        blank=True,
    )
    category = models.ForeignKey(
        AssetCategory,
        on_delete=models.PROTECT,
        related_name="assets",
    )
    item = models.ForeignKey(
        "inventory.InventoryItem",
        on_delete=models.PROTECT,
        related_name="assets",
        null=True,
        blank=True,
    )
    store = models.ForeignKey(
        "inventory.Store",
        on_delete=models.PROTECT,
        related_name="assets",
        null=True,
        blank=True,
    )
    procurement_grn_line = models.ForeignKey(
        "procurement.GoodsReceivedNoteLine",
        on_delete=models.PROTECT,
        related_name="assets",
        null=True,
        blank=True,
    )
    asset_tag = models.CharField(max_length=80)
    serial_number = models.CharField(max_length=120, blank=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    purchase_date = models.DateField(null=True, blank=True)
    purchase_cost = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    depreciation_method = models.CharField(
        max_length=20,
        choices=DepreciationMethod.choices,
        default=DepreciationMethod.NONE,
    )
    useful_life_months = models.PositiveIntegerField(null=True, blank=True)
    residual_value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    accumulated_depreciation = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    depreciation_posted_through = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.IN_STORE)
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="assigned_assets",
        null=True,
        blank=True,
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    disposal_date = models.DateField(null=True, blank=True)
    disposal_reason = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["asset_tag"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "asset_tag"], name="uq_asset_tag"
            ),
            models.CheckConstraint(
                condition=models.Q(residual_value__gte=0),
                name="ck_asset_residual_value_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(accumulated_depreciation__gte=0),
                name="ck_asset_accumulated_depreciation_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
        ]

    def __str__(self):
        return f"{self.asset_tag} - {self.name}"


class AssetAssignment(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        RETURNED = "returned", "Returned"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="asset_assignments",
        null=True,
        blank=True,
    )
    asset = models.ForeignKey(
        Asset,
        on_delete=models.PROTECT,
        related_name="assignments",
    )
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="asset_assignment_records",
    )
    assigned_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="asset_assignment_actions",
        null=True,
        blank=True,
    )
    assigned_at = models.DateTimeField(default=timezone.now)
    returned_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-assigned_at"]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
        ]

    def __str__(self):
        return f"{self.asset.asset_tag} -> {self.assigned_to}"


class AssetDepreciation(InstitutionScopedModel, AuditableModel):
    asset = models.ForeignKey(
        Asset,
        on_delete=models.PROTECT,
        related_name="depreciation_entries",
    )
    period = models.DateField()
    method = models.CharField(
        max_length=20,
        choices=Asset.DepreciationMethod.choices,
        default=Asset.DepreciationMethod.STRAIGHT_LINE,
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    accumulated_depreciation = models.DecimalField(max_digits=14, decimal_places=2)
    book_value = models.DecimalField(max_digits=14, decimal_places=2)
    posted_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="asset_depreciation_entries",
        null=True,
        blank=True,
    )
    journal_entry = models.ForeignKey(
        "accounting.JournalEntry",
        on_delete=models.SET_NULL,
        related_name="asset_depreciation_entries",
        null=True,
        blank=True,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-period", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["asset", "period"], name="uq_asset_depreciation_period"
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="ck_asset_depreciation_amount_positive",
            ),
        ]
        indexes = [
            models.Index(fields=["institution", "period"]),
        ]

    def __str__(self):
        return f"{self.asset.asset_tag} - {self.period}"


class AssetMaintenanceSchedule(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="asset_maintenance_schedules",
        null=True,
        blank=True,
    )
    asset = models.ForeignKey(
        Asset,
        on_delete=models.PROTECT,
        related_name="maintenance_schedules",
    )
    title = models.CharField(max_length=180)
    scheduled_date = models.DateField()
    frequency_days = models.PositiveIntegerField(null=True, blank=True)
    vendor = models.CharField(max_length=180, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="completed_asset_maintenance",
        null=True,
        blank=True,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["scheduled_date", "asset__asset_tag"]
        indexes = [
            models.Index(fields=["institution", "campus", "status", "scheduled_date"]),
        ]

    def __str__(self):
        return f"{self.asset.asset_tag} - {self.title}"


class AssetDisposalRequest(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        DISPOSED = "disposed", "Disposed"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="asset_disposal_requests",
        null=True,
        blank=True,
    )
    asset = models.ForeignKey(
        Asset,
        on_delete=models.PROTECT,
        related_name="disposal_requests",
    )
    reason = models.TextField()
    requested_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="requested_asset_disposals",
        null=True,
        blank=True,
    )
    requested_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="approved_asset_disposals",
        null=True,
        blank=True,
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    journal_entry = models.ForeignKey(
        "accounting.JournalEntry",
        on_delete=models.SET_NULL,
        related_name="asset_disposal_requests",
        null=True,
        blank=True,
    )
    proceeds_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    proceeds_recorded_at = models.DateTimeField(null=True, blank=True)
    proceeds_recorded_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="recorded_asset_disposal_proceeds",
        null=True,
        blank=True,
    )
    proceeds_journal_entry = models.ForeignKey(
        "accounting.JournalEntry",
        on_delete=models.SET_NULL,
        related_name="asset_disposal_proceeds_requests",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-requested_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["asset"],
                condition=models.Q(status="pending"),
                name="uq_asset_pending_disposal_request",
            ),
            models.CheckConstraint(
                condition=Q(proceeds_amount__isnull=True)
                | Q(proceeds_amount__gte=0),
                name="ck_asset_disposal_proceeds_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
        ]

    def __str__(self):
        return f"{self.asset.asset_tag} - {self.status}"


class AssetAccountingPolicy(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        APPROVED = "approved", "Approved"
        RETIRED = "retired", "Retired"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="asset_accounting_policies",
        null=True,
        blank=True,
    )
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    effective_from = models.DateField(default=timezone.localdate)
    effective_to = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_asset_accounting_policies",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    depreciation_method = models.CharField(
        max_length=20,
        choices=Asset.DepreciationMethod.choices,
        default=Asset.DepreciationMethod.NONE,
    )
    useful_life_months = models.PositiveIntegerField(null=True, blank=True)
    residual_value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    depreciation_expense_account = models.ForeignKey(
        "accounting.LedgerAccount",
        on_delete=models.PROTECT,
        related_name="asset_depreciation_expense_policies",
        null=True,
        blank=True,
    )
    accumulated_depreciation_account = models.ForeignKey(
        "accounting.LedgerAccount",
        on_delete=models.PROTECT,
        related_name="asset_accumulated_depreciation_policies",
        null=True,
        blank=True,
    )
    asset_cost_account = models.ForeignKey(
        "accounting.LedgerAccount",
        on_delete=models.PROTECT,
        related_name="asset_cost_policies",
        null=True,
        blank=True,
    )
    disposal_loss_account = models.ForeignKey(
        "accounting.LedgerAccount",
        on_delete=models.PROTECT,
        related_name="asset_disposal_loss_policies",
        null=True,
        blank=True,
    )
    disposal_proceeds_account = models.ForeignKey(
        "accounting.LedgerAccount",
        on_delete=models.PROTECT,
        related_name="asset_disposal_proceeds_policies",
        null=True,
        blank=True,
    )
    disposal_gain_account = models.ForeignKey(
        "accounting.LedgerAccount",
        on_delete=models.PROTECT,
        related_name="asset_disposal_gain_policies",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-effective_from", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "code"], name="uq_asset_accounting_policy_code"
            ),
            models.CheckConstraint(
                condition=Q(effective_to__isnull=True)
                | Q(effective_to__gte=models.F("effective_from")),
                name="ck_asset_policy_effective_window",
            ),
            models.CheckConstraint(
                condition=Q(residual_value__gte=0),
                name="ck_asset_policy_residual_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["institution", "campus", "is_active", "effective_from"]),
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"
