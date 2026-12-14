from rest_framework.routers import DefaultRouter

from .api import (
    BookCopyViewSet,
    BookLoanViewSet,
    BookReservationViewSet,
    BookViewSet,
    CatalogueImportViewSet,
    DigitalResourceViewSet,
    LibraryCategoryViewSet,
    LibraryFineViewSet,
    LibraryMemberViewSet,
    LibraryNotificationWebhookViewSet,
    PublicLibraryViewSet,
)

router = DefaultRouter()
router.register(r"categories", LibraryCategoryViewSet, basename="library-category")
router.register(r"books", BookViewSet, basename="library-book")
router.register(r"book-copies", BookCopyViewSet, basename="library-book-copy")
router.register(r"members", LibraryMemberViewSet, basename="library-member")
router.register(r"loans", BookLoanViewSet, basename="library-loan")
router.register(r"reservations", BookReservationViewSet, basename="library-reservation")
router.register(r"fines", LibraryFineViewSet, basename="library-fine")
router.register(
    r"catalogue-imports", CatalogueImportViewSet, basename="library-catalogue-import"
)
router.register(
    r"digital-resources", DigitalResourceViewSet, basename="library-digital-resource"
)
router.register(r"public", PublicLibraryViewSet, basename="library-public")
router.register(
    r"notification-webhook",
    LibraryNotificationWebhookViewSet,
    basename="library-notification-webhook",
)

urlpatterns = router.urls
