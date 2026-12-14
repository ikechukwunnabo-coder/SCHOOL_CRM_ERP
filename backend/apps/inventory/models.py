from django.db import models
from django.utils import timezone

from apps.core.models import AuditableModel, InstitutionScopedModel


class InventoryCategory(InstitutionScopedModel, AuditableModel):
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "code"], name="uq_inventory_category_code"
            )
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class Store(InstitutionScopedModel, AuditableModel):
    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="inventory_stores",
        null=True,
        blank=True,
    )
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    location = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "code"], name="uq_inventory_store_code")
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class InventoryItem(InstitutionScopedModel, AuditableModel):
    class ItemType(models.TextChoices):
        CONSUMABLE = "consumable", "Consumable"
        STOCK_MANAGED = "stock_managed", "Stock Managed"
        NON_STOCK = "non_stock", "Non-Stock"
        ASSET_CONTROLLED = "asset_controlled", "Asset Controlled"

    sku = models.CharField(max_length=60)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        InventoryCategory,
        on_delete=models.SET_NULL,
        related_name="items",
        null=True,
        blank=True,
    )
    unit_of_measure = models.CharField(max_length=30)
    barcode = models.CharField(max_length=100, blank=True)
    item_type = models.CharField(max_length=30, choices=ItemType.choices)
    reorder_level = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    minimum_stock_level = models.DecimalField(
        max_digits=14, decimal_places=3, null=True, blank=True
    )
    maximum_stock_level = models.DecimalField(
        max_digits=14, decimal_places=3, null=True, blank=True
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "sku"], name="uq_inventory_item_sku")
        ]

    def __str__(self):
        return f"{self.sku} - {self.name}"

    @property
    def is_stock_tracked(self):
        return self.item_type in {
            self.ItemType.CONSUMABLE,
            self.ItemType.STOCK_MANAGED,
        }


class StockBalance(InstitutionScopedModel, AuditableModel):
    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="inventory_stock_balances",
        null=True,
        blank=True,
    )
    item = models.ForeignKey(InventoryItem, on_delete=models.PROTECT, related_name="stock_balances")
    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="stock_balances")
    quantity_on_hand = models.DecimalField(max_digits=14, decimal_places=3, default=0)

    class Meta:
        ordering = ["item__name", "store__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["item", "store"], name="uq_inventory_stock_balance_item_store"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity_on_hand__gte=0),
                name="ck_inventory_stock_balance_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.item.sku} @ {self.store.code}: {self.quantity_on_hand}"


class StockMovement(InstitutionScopedModel, AuditableModel):
    class MovementType(models.TextChoices):
        OPENING = "opening", "Opening"
        RECEIPT = "receipt", "Receipt"
        ISSUE = "issue", "Issue"
        TRANSFER = "transfer", "Transfer"
        TRANSFER_OUT = "transfer_out", "Transfer Out"
        TRANSFER_IN = "transfer_in", "Transfer In"
        RETURN = "return", "Return"
        ADJUSTMENT = "adjustment", "Adjustment"
        COUNT = "count", "Count"

    class Direction(models.TextChoices):
        IN = "in", "In"
        OUT = "out", "Out"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="inventory_stock_movements",
        null=True,
        blank=True,
    )
    item = models.ForeignKey(
        InventoryItem, on_delete=models.PROTECT, related_name="stock_movements"
    )
    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="stock_movements")
    to_store = models.ForeignKey(
        Store,
        on_delete=models.PROTECT,
        related_name="incoming_stock_movements",
        null=True,
        blank=True,
    )
    movement_type = models.CharField(max_length=30, choices=MovementType.choices)
    direction = models.CharField(max_length=10, choices=Direction.choices)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    reference_type = models.CharField(max_length=60, blank=True)
    reference_id = models.CharField(max_length=80, blank=True)
    reason = models.TextField(blank=True)
    occurred_at = models.DateTimeField(default=timezone.now)
    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="inventory_approved_movements",
        null=True,
        blank=True,
    )
    reversal_of = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        related_name="reversals",
        null=True,
        blank=True,
    )
    is_reversed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-occurred_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="ck_inventory_movement_positive_quantity"
            )
        ]
        indexes = [
            models.Index(fields=["institution", "item", "occurred_at"]),
            models.Index(fields=["institution", "store", "occurred_at"]),
        ]

    def __str__(self):
        return f"{self.movement_type}: {self.quantity} {self.item.sku}"


class StockCount(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="inventory_stock_counts",
        null=True,
        blank=True,
    )
    store = models.ForeignKey(
        Store,
        on_delete=models.PROTECT,
        related_name="stock_counts",
    )
    reference = models.CharField(max_length=80, blank=True)
    count_date = models.DateField(default=timezone.localdate)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    completed_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="inventory_approved_stock_counts",
        null=True,
        blank=True,
    )
    reconciliation_reference_id = models.CharField(max_length=80, blank=True)

    class Meta:
        ordering = ["-count_date", "-created_at"]
        indexes = [
            models.Index(fields=["institution", "store", "count_date"]),
        ]

    def __str__(self):
        return self.reference or f"Stock count {self.pk}"


class StockCountLine(InstitutionScopedModel, AuditableModel):
    stock_count = models.ForeignKey(
        StockCount,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    item = models.ForeignKey(
        InventoryItem,
        on_delete=models.PROTECT,
        related_name="stock_count_lines",
    )
    expected_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    counted_quantity = models.DecimalField(
        max_digits=14, decimal_places=3, null=True, blank=True
    )
    notes = models.TextField(blank=True)
    is_reconciled = models.BooleanField(default=False)

    class Meta:
        ordering = ["item__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["stock_count", "item"], name="uq_inventory_stock_count_line_item"
            ),
            models.CheckConstraint(
                condition=models.Q(expected_quantity__gte=0),
                name="ck_inventory_stock_count_line_expected_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(counted_quantity__isnull=True)
                | models.Q(counted_quantity__gte=0),
                name="ck_inventory_stock_count_line_counted_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.stock_count} - {self.item.sku}"

    @property
    def variance(self):
        if self.counted_quantity is None:
            return None
        return self.counted_quantity - self.expected_quantity
