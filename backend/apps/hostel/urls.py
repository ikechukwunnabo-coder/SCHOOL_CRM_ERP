from rest_framework.routers import DefaultRouter

from .api import (
    HostelAttendanceViewSet,
    HostelBedViewSet,
    HostelIncidentViewSet,
    HostelOccupancyViewSet,
    HostelRoommatePreferenceViewSet,
    HostelRoomViewSet,
    HostelViewSet,
    HostelWardenViewSet,
)

router = DefaultRouter()
router.register(r"hostels", HostelViewSet, basename="hostel-hostel")
router.register(r"rooms", HostelRoomViewSet, basename="hostel-room")
router.register(r"beds", HostelBedViewSet, basename="hostel-bed")
router.register(r"wardens", HostelWardenViewSet, basename="hostel-warden")
router.register(
    r"occupancies", HostelOccupancyViewSet, basename="hostel-occupancy"
)
router.register(r"incidents", HostelIncidentViewSet, basename="hostel-incident")
router.register(r"attendance", HostelAttendanceViewSet, basename="hostel-attendance")
router.register(
    r"roommate-preferences",
    HostelRoommatePreferenceViewSet,
    basename="hostel-roommate-preference",
)

urlpatterns = router.urls
