from rest_framework.routers import DefaultRouter

from .api import (
    GoodsReceivedNoteLineViewSet,
    GoodsReceivedNoteViewSet,
    PurchaseOrderLineViewSet,
    PurchaseOrderViewSet,
    PurchaseRequisitionLineViewSet,
    PurchaseRequisitionViewSet,
    SupplierQuotationLineViewSet,
    SupplierQuotationViewSet,
    SupplierReturnAssetViewSet,
    SupplierReturnLineViewSet,
    SupplierReturnViewSet,
    SupplierViewSet,
)

router = DefaultRouter()
router.register(r"suppliers", SupplierViewSet, basename="procurement-supplier")
router.register(
    r"requisitions", PurchaseRequisitionViewSet, basename="procurement-requisition"
)
router.register(
    r"requisition-lines",
    PurchaseRequisitionLineViewSet,
    basename="procurement-requisition-line",
)
router.register(r"quotations", SupplierQuotationViewSet, basename="procurement-quotation")
router.register(
    r"quotation-lines",
    SupplierQuotationLineViewSet,
    basename="procurement-quotation-line",
)
router.register(r"purchase-orders", PurchaseOrderViewSet, basename="procurement-order")
router.register(
    r"purchase-order-lines",
    PurchaseOrderLineViewSet,
    basename="procurement-order-line",
)
router.register(r"grns", GoodsReceivedNoteViewSet, basename="procurement-grn")
router.register(
    r"grn-lines", GoodsReceivedNoteLineViewSet, basename="procurement-grn-line"
)
router.register(
    r"supplier-returns", SupplierReturnViewSet, basename="procurement-supplier-return"
)
router.register(
    r"supplier-return-lines",
    SupplierReturnLineViewSet,
    basename="procurement-supplier-return-line",
)
router.register(
    r"supplier-return-assets",
    SupplierReturnAssetViewSet,
    basename="procurement-supplier-return-asset",
)

urlpatterns = router.urls
