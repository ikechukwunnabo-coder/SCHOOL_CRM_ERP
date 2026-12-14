from rest_framework.routers import DefaultRouter

from .api import (
    InventoryCategoryViewSet,
    InventoryItemViewSet,
    StockBalanceViewSet,
    StockCountLineViewSet,
    StockCountViewSet,
    StockMovementViewSet,
    StoreViewSet,
)

router = DefaultRouter()
router.register(r"categories", InventoryCategoryViewSet, basename="inventory-category")
router.register(r"stores", StoreViewSet, basename="inventory-store")
router.register(r"items", InventoryItemViewSet, basename="inventory-item")
router.register(r"stock-balances", StockBalanceViewSet, basename="inventory-stock-balance")
router.register(r"stock-movements", StockMovementViewSet, basename="inventory-stock-movement")
router.register(r"stock-counts", StockCountViewSet, basename="inventory-stock-count")
router.register(
    r"stock-count-lines", StockCountLineViewSet, basename="inventory-stock-count-line"
)

urlpatterns = router.urls
