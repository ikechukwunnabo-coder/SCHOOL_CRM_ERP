from rest_framework.routers import DefaultRouter

from .api import (
    AssetAccountingPolicyViewSet,
    AssetAssignmentViewSet,
    AssetCategoryViewSet,
    AssetDepreciationViewSet,
    AssetDisposalRequestViewSet,
    AssetMaintenanceScheduleViewSet,
    AssetViewSet,
)

router = DefaultRouter()
router.register(r"asset-categories", AssetCategoryViewSet, basename="asset-category")
router.register(r"assets", AssetViewSet, basename="asset")
router.register(
    r"asset-assignments", AssetAssignmentViewSet, basename="asset-assignment"
)
router.register(
    r"asset-depreciations", AssetDepreciationViewSet, basename="asset-depreciation"
)
router.register(
    r"asset-maintenance",
    AssetMaintenanceScheduleViewSet,
    basename="asset-maintenance-schedule",
)
router.register(
    r"asset-disposal-requests",
    AssetDisposalRequestViewSet,
    basename="asset-disposal-request",
)
router.register(
    r"asset-accounting-policies",
    AssetAccountingPolicyViewSet,
    basename="asset-accounting-policy",
)

urlpatterns = router.urls
