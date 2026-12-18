from rest_framework.routers import DefaultRouter

from .api import (
    CmsMediaAssetViewSet,
    CmsMenuItemViewSet,
    CmsPageViewSet,
    CmsPostViewSet,
    CmsRedirectViewSet,
    PublicCmsViewSet,
)

router = DefaultRouter()
router.register(r"pages", CmsPageViewSet, basename="cms-page")
router.register(r"posts", CmsPostViewSet, basename="cms-post")
router.register(r"menu-items", CmsMenuItemViewSet, basename="cms-menu-item")
router.register(r"redirects", CmsRedirectViewSet, basename="cms-redirect")
router.register(r"media", CmsMediaAssetViewSet, basename="cms-media")
router.register(r"public", PublicCmsViewSet, basename="cms-public")

urlpatterns = router.urls
