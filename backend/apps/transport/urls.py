from rest_framework.routers import DefaultRouter

from .api import (
    RouteStopViewSet,
    RouteViewSet,
    StudentRouteAssignmentViewSet,
    TransportStaffViewSet,
    VehicleFuelLogViewSet,
    VehicleViewSet,
)

router = DefaultRouter()
router.register(r"vehicles", VehicleViewSet, basename="transport-vehicle")
router.register(
    r"fuel-logs", VehicleFuelLogViewSet, basename="transport-fuel-log"
)
router.register(r"staff", TransportStaffViewSet, basename="transport-staff")
router.register(r"routes", RouteViewSet, basename="transport-route")
router.register(r"route-stops", RouteStopViewSet, basename="transport-route-stop")
router.register(
    r"student-assignments",
    StudentRouteAssignmentViewSet,
    basename="transport-student-assignment",
)

urlpatterns = router.urls
