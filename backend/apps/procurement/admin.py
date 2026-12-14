from django.contrib import admin

from .models import (
    GoodsReceivedNote,
    GoodsReceivedNoteLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequisition,
    PurchaseRequisitionLine,
    Supplier,
    SupplierQuotation,
    SupplierQuotationLine,
    SupplierReturn,
    SupplierReturnAsset,
    SupplierReturnLine,
)

admin.site.register(Supplier)
admin.site.register(PurchaseRequisition)
admin.site.register(PurchaseRequisitionLine)
admin.site.register(SupplierQuotation)
admin.site.register(SupplierQuotationLine)
admin.site.register(PurchaseOrder)
admin.site.register(PurchaseOrderLine)
admin.site.register(GoodsReceivedNote)
admin.site.register(GoodsReceivedNoteLine)
admin.site.register(SupplierReturn)
admin.site.register(SupplierReturnLine)
admin.site.register(SupplierReturnAsset)
