from django.db import models
from django.utils import timezone

from apps.core.models import AuditableModel, InstitutionScopedModel


class Supplier(InstitutionScopedModel, AuditableModel):
    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="procurement_suppliers",
        null=True,
        blank=True,
    )
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=180)
    contact_person = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "code"], name="uq_procurement_supplier_code"
            )
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class PurchaseRequisition(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="procurement_requisitions",
        null=True,
        blank=True,
    )
    reference = models.CharField(max_length=80)
    requested_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="procurement_requisitions",
        null=True,
        blank=True,
    )
    needed_by = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="approved_procurement_requisitions",
        null=True,
        blank=True,
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="submitted_procurement_requisitions",
        null=True,
        blank=True,
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="rejected_procurement_requisitions",
        null=True,
        blank=True,
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    decision_notes = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "reference"], name="uq_procurement_requisition_reference"
            )
        ]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
        ]

    def __str__(self):
        return self.reference


class PurchaseRequisitionLine(InstitutionScopedModel, AuditableModel):
    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    item = models.ForeignKey(
        "inventory.InventoryItem",
        on_delete=models.PROTECT,
        related_name="requisition_lines",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    estimated_unit_cost = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["item__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["requisition", "item"], name="uq_procurement_requisition_line_item"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="ck_procurement_requisition_line_quantity_positive",
            ),
        ]

    def __str__(self):
        return f"{self.requisition} - {self.item.sku}"


class SupplierQuotation(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        RECEIVED = "received", "Received"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="procurement_quotations",
        null=True,
        blank=True,
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="quotations",
    )
    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.SET_NULL,
        related_name="quotations",
        null=True,
        blank=True,
    )
    reference = models.CharField(max_length=80)
    quote_date = models.DateField(default=timezone.localdate)
    valid_until = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    received_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="received_procurement_quotations",
        null=True,
        blank=True,
    )
    received_at = models.DateTimeField(null=True, blank=True)
    accepted_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="accepted_procurement_quotations",
        null=True,
        blank=True,
    )
    accepted_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="rejected_procurement_quotations",
        null=True,
        blank=True,
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    decision_notes = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-quote_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "reference"], name="uq_procurement_quotation_reference"
            )
        ]

    def __str__(self):
        return self.reference


class SupplierQuotationLine(InstitutionScopedModel, AuditableModel):
    quotation = models.ForeignKey(
        SupplierQuotation,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    item = models.ForeignKey(
        "inventory.InventoryItem",
        on_delete=models.PROTECT,
        related_name="quotation_lines",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2)
    lead_time_days = models.PositiveIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["item__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["quotation", "item"], name="uq_procurement_quotation_line_item"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="ck_procurement_quotation_line_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_cost__gte=0),
                name="ck_procurement_quotation_line_cost_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.quotation} - {self.item.sku}"


class PurchaseOrder(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        APPROVED = "approved", "Approved"
        ORDERED = "ordered", "Ordered"
        RECEIVED = "received", "Received"
        CANCELLED = "cancelled", "Cancelled"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="procurement_orders",
        null=True,
        blank=True,
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.SET_NULL,
        related_name="purchase_orders",
        null=True,
        blank=True,
    )
    quotation = models.ForeignKey(
        SupplierQuotation,
        on_delete=models.SET_NULL,
        related_name="purchase_orders",
        null=True,
        blank=True,
    )
    reference = models.CharField(max_length=80)
    order_date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="approved_procurement_orders",
        null=True,
        blank=True,
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    total_amount = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-order_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "reference"], name="uq_procurement_order_reference"
            )
        ]
        indexes = [
            models.Index(fields=["institution", "campus", "status"]),
        ]

    def __str__(self):
        return self.reference


class PurchaseOrderLine(InstitutionScopedModel, AuditableModel):
    order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    item = models.ForeignKey(
        "inventory.InventoryItem",
        on_delete=models.PROTECT,
        related_name="order_lines",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2)
    received_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["item__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["order", "item"], name="uq_procurement_order_line_item"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="ck_procurement_order_line_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_cost__gte=0),
                name="ck_procurement_order_line_cost_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(received_quantity__gte=0),
                name="ck_procurement_order_line_received_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.order} - {self.item.sku}"


class GoodsReceivedNote(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        POSTED = "posted", "Posted"
        REVERSED = "reversed", "Reversed"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="procurement_grns",
        null=True,
        blank=True,
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.PROTECT,
        related_name="goods_received_notes",
    )
    store = models.ForeignKey(
        "inventory.Store",
        on_delete=models.PROTECT,
        related_name="goods_received_notes",
    )
    reference = models.CharField(max_length=80)
    received_date = models.DateField(default=timezone.localdate)
    received_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="received_procurement_grns",
        null=True,
        blank=True,
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.POSTED)
    inventory_reference_id = models.CharField(max_length=80, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-received_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "reference"], name="uq_procurement_grn_reference"
            )
        ]

    def __str__(self):
        return self.reference


class GoodsReceivedNoteLine(InstitutionScopedModel, AuditableModel):
    grn = models.ForeignKey(
        GoodsReceivedNote,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    order_line = models.ForeignKey(
        PurchaseOrderLine,
        on_delete=models.PROTECT,
        related_name="grn_lines",
    )
    item = models.ForeignKey(
        "inventory.InventoryItem",
        on_delete=models.PROTECT,
        related_name="grn_lines",
    )
    quantity_received = models.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2)
    inventory_movement_reference_id = models.CharField(max_length=80, blank=True)
    asset_routing_required = models.BooleanField(default=False)
    asset_routing_completed = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["item__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["grn", "order_line"], name="uq_procurement_grn_line_order_line"
            ),
            models.CheckConstraint(
                condition=models.Q(quantity_received__gt=0),
                name="ck_procurement_grn_line_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_cost__gte=0),
                name="ck_procurement_grn_line_cost_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.grn} - {self.item.sku}"


class SupplierReturn(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        POSTED = "posted", "Posted"

    campus = models.ForeignKey(
        "institutions.Campus",
        on_delete=models.PROTECT,
        related_name="procurement_supplier_returns",
        null=True,
        blank=True,
    )
    grn = models.ForeignKey(
        GoodsReceivedNote,
        on_delete=models.PROTECT,
        related_name="supplier_returns",
    )
    reference = models.CharField(max_length=80)
    returned_date = models.DateField(default=timezone.localdate)
    returned_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="procurement_supplier_returns",
        null=True,
        blank=True,
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.POSTED)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-returned_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "reference"], name="uq_procurement_supplier_return_ref"
            )
        ]

    def __str__(self):
        return self.reference


class SupplierReturnLine(InstitutionScopedModel, AuditableModel):
    supplier_return = models.ForeignKey(
        SupplierReturn,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    grn_line = models.ForeignKey(
        GoodsReceivedNoteLine,
        on_delete=models.PROTECT,
        related_name="supplier_return_lines",
    )
    item = models.ForeignKey(
        "inventory.InventoryItem",
        on_delete=models.PROTECT,
        related_name="supplier_return_lines",
    )
    quantity_returned = models.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2)
    inventory_movement_reference_id = models.CharField(max_length=80, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["item__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["supplier_return", "grn_line"],
                name="uq_procurement_supplier_return_line_grn_line",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity_returned__gt=0),
                name="ck_procurement_supplier_return_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_cost__gte=0),
                name="ck_procurement_supplier_return_cost_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.supplier_return} - {self.item.sku}"


class SupplierReturnAsset(InstitutionScopedModel, AuditableModel):
    supplier_return_line = models.ForeignKey(
        SupplierReturnLine,
        on_delete=models.CASCADE,
        related_name="returned_assets",
    )
    asset = models.ForeignKey(
        "asset_management.Asset",
        on_delete=models.PROTECT,
        related_name="supplier_return_links",
    )

    class Meta:
        ordering = ["asset__asset_tag"]
        constraints = [
            models.UniqueConstraint(
                fields=["asset"],
                name="uq_procurement_supplier_return_asset",
            )
        ]
        indexes = [
            models.Index(fields=["institution", "supplier_return_line"]),
        ]

    def __str__(self):
        return f"{self.supplier_return_line} - {self.asset.asset_tag}"
