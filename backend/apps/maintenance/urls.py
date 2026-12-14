from rest_framework.routers import DefaultRouter

from .api import (
    MaintenanceProviderWebhookViewSet,
    MaintenanceRequestViewSet,
    WorkOrderDispatchEventViewSet,
    WorkOrderDispatchViewSet,
    WorkOrderPartIssueViewSet,
    WorkOrderUpdateViewSet,
    WorkOrderViewSet,
)

router = DefaultRouter()
router.register(
    r"requests", MaintenanceRequestViewSet, basename="maintenance-request"
)
router.register(r"work-orders", WorkOrderViewSet, basename="maintenance-work-order")
router.register(
    r"work-order-updates", WorkOrderUpdateViewSet, basename="maintenance-work-order-update"
)
router.register(
    r"work-order-parts",
    WorkOrderPartIssueViewSet,
    basename="maintenance-work-order-part",
)
router.register(
    r"work-order-dispatches",
    WorkOrderDispatchViewSet,
    basename="maintenance-work-order-dispatch",
)
router.register(
    r"work-order-dispatch-events",
    WorkOrderDispatchEventViewSet,
    basename="maintenance-work-order-dispatch-event",
)
router.register(
    r"provider-webhook",
    MaintenanceProviderWebhookViewSet,
    basename="maintenance-provider-webhook",
)

urlpatterns = router.urls
