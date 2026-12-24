import re
from urllib.parse import urlencode, urlparse
from uuid import UUID
from xml.sax.saxutils import escape

from django.conf import settings
from django.db.models import Max
from django.http import FileResponse
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import (
    action,
    api_view,
    authentication_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.audit.models import AuditLog
from apps.audit.services import log_event
from apps.core.storage import prepare_document_upload, scan_document
from apps.core.throttling import PublicRateThrottle
from apps.permissions.permissions import (
    HasActiveInstitutionRole,
    HasInstitutionContext,
    HasModuleVerbPermission,
    IsAuthenticatedAndActive,
    IsCampusScoped,
    IsInstitutionScoped,
)

from .models import (
    CmsHomeSection,
    CmsMediaAsset,
    CmsMenuItem,
    CmsPage,
    CmsPageRevision,
    CmsPost,
    CmsPostRevision,
    CmsRedirect,
    publish_if_needed,
)

PUBLIC_IMAGE_CONTENT_TYPES = {"image/png", "image/jpeg"}
PUBLIC_DOCUMENT_CONTENT_TYPES = {"application/pdf"}
PUBLIC_MEDIA_CONTENT_TYPES = PUBLIC_IMAGE_CONTENT_TYPES | PUBLIC_DOCUMENT_CONTENT_TYPES


def cms_public_url(request, path):
    base = getattr(settings, "CMS_PUBLIC_SITE_URL", "").rstrip("/")
    return f"{base}{path}" if base else request.build_absolute_uri(path)


def serializer_for(model_class, read_only=()):
    class Serializer(serializers.ModelSerializer):
        class Meta:
            model = model_class
            fields = "__all__"
            read_only_fields = [
                "id",
                "created_at",
                "updated_at",
                "created_by",
                "updated_by",
                *read_only,
            ]

    Serializer.__name__ = f"{model_class.__name__}Serializer"
    return Serializer


def validate_public_link(value, allow_blank=False):
    link = (value or "").strip()
    if not link:
        if allow_blank:
            return ""
        raise serializers.ValidationError("Link is required.")
    if link.startswith("/") and not link.startswith("//") and "\\" not in link:
        return link
    parsed = urlparse(link)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return link
    raise serializers.ValidationError("Link must be a relative path or an http(s) URL.")


def public_media_payload(media, institution_id):
    if (
        not media
        or str(media.institution_id) != str(institution_id)
        or not media.is_public
        or media.content_type not in PUBLIC_IMAGE_CONTENT_TYPES
    ):
        return None
    return {
        "id": str(media.id),
        "title": media.title,
        "alt_text": media.alt_text,
        "content_type": media.content_type,
        "src": f"/cms/public/media/{media.id}/content/",
    }


class CmsPageSerializer(serializers.ModelSerializer):
    class Meta:
        model = CmsPage
        fields = "__all__"
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
            "published_at",
            "scheduled_publish_at",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        qs = CmsMediaAsset.objects.all()
        if user and getattr(user, "is_authenticated", False) and not user.is_superuser:
            qs = qs.filter(institution_id=user.institution_id)
        self.fields["featured_media"].queryset = qs

    def validate_featured_media(self, value):
        if not value:
            return value
        institution = None
        if self.instance is not None:
            institution = self.instance.institution_id
        else:
            request = self.context.get("request")
            user = getattr(request, "user", None)
            if user and not user.is_superuser:
                institution = user.institution_id
            else:
                institution = self.initial_data.get("institution")
        if institution and str(value.institution_id) != str(institution):
            raise serializers.ValidationError("Featured media must belong to the same institution.")
        if not value.is_public or value.content_type not in PUBLIC_IMAGE_CONTENT_TYPES:
            raise serializers.ValidationError("Featured media must be a public approved image.")
        return value


class CmsPostSerializer(serializers.ModelSerializer):
    class Meta:
        model = CmsPost
        fields = "__all__"
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
            "published_at",
            "scheduled_publish_at",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        qs = CmsMediaAsset.objects.all()
        if user and getattr(user, "is_authenticated", False) and not user.is_superuser:
            qs = qs.filter(institution_id=user.institution_id)
        self.fields["featured_media"].queryset = qs

    def validate_featured_media(self, value):
        if not value:
            return value
        institution = None
        if self.instance is not None:
            institution = self.instance.institution_id
        else:
            request = self.context.get("request")
            user = getattr(request, "user", None)
            if user and not user.is_superuser:
                institution = user.institution_id
            else:
                institution = self.initial_data.get("institution")
        if institution and str(value.institution_id) != str(institution):
            raise serializers.ValidationError("Featured media must belong to the same institution.")
        if not value.is_public or value.content_type not in PUBLIC_IMAGE_CONTENT_TYPES:
            raise serializers.ValidationError("Featured media must be a public approved image.")
        return value


class CmsHistorySerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, default="")

    class Meta:
        model = AuditLog
        fields = ["id", "action", "actor_email", "change_summary", "reason", "created_at"]


class CmsScheduleSerializer(serializers.Serializer):
    scheduled_publish_at = serializers.DateTimeField()


class CmsRedirectSerializer(serializers.ModelSerializer):
    class Meta:
        model = CmsRedirect
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "created_by", "updated_by"]

    def validate_from_path(self, value):
        if not value.startswith("/") or value.startswith("//"):
            raise serializers.ValidationError("Must be an absolute internal path.")
        return value

    def validate_to_path(self, value):
        if not value.startswith("/") or value.startswith("//"):
            raise serializers.ValidationError("Must be an absolute internal path.")
        return value

    def validate(self, attrs):
        from_path = attrs.get("from_path", getattr(self.instance, "from_path", None))
        to_path = attrs.get("to_path", getattr(self.instance, "to_path", None))
        if from_path and from_path == to_path:
            raise serializers.ValidationError({"to_path": "Target must differ from source."})
        return attrs


class CmsMediaAssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = CmsMediaAsset
        fields = [
            "id",
            "title",
            "file",
            "original_name",
            "content_type",
            "size",
            "is_public",
            "alt_text",
            "created_at",
        ]
        read_only_fields = ["id", "original_name", "content_type", "size", "created_at"]
        extra_kwargs = {"file": {"write_only": True}}


CMS_REVISION_MODELS = {CmsPage: CmsPageRevision, CmsPost: CmsPostRevision}
CMS_SNAPSHOT_FIELDS = {
    CmsPage: (
        "slug",
        "title",
        "body",
        "status",
        "is_public",
        "featured_media_id",
        "seo_title",
        "meta_description",
        "og_title",
        "og_description",
        "og_image_url",
    ),
    CmsPost: (
        "slug",
        "title",
        "excerpt",
        "body",
        "kind",
        "status",
        "featured_media_id",
        "seo_title",
        "meta_description",
        "og_title",
        "og_description",
        "og_image_url",
    ),
}


def revision_serializer_for(model_class):
    class RevisionSerializer(serializers.ModelSerializer):
        created_by_email = serializers.CharField(
            source="created_by.email", read_only=True, default=""
        )

        class Meta:
            model = model_class
            fields = ["id", "version", "snapshot", "created_by_email", "created_at"]

    RevisionSerializer.__name__ = f"{model_class.__name__}Serializer"
    return RevisionSerializer


CMS_REVISION_SERIALIZERS = {
    model: revision_serializer_for(model) for model in (CmsPageRevision, CmsPostRevision)
}


def cms_snapshot(obj):
    snapshot = {field: getattr(obj, field) for field in CMS_SNAPSHOT_FIELDS[type(obj)]}
    if "featured_media_id" in snapshot and snapshot["featured_media_id"] is not None:
        snapshot["featured_media_id"] = str(snapshot["featured_media_id"])
    for field in ("published_at", "scheduled_publish_at"):
        snapshot[field] = getattr(obj, field).isoformat() if getattr(obj, field) else None
    if isinstance(obj, CmsPost):
        snapshot["event_date"] = obj.event_date.isoformat() if obj.event_date else None
    return snapshot


def apply_cms_snapshot(obj, snapshot):
    for field in CMS_SNAPSHOT_FIELDS[type(obj)]:
        if field in snapshot:
            setattr(obj, field, snapshot[field])
    from django.utils.dateparse import parse_datetime

    for field in ("published_at", "scheduled_publish_at"):
        value = snapshot.get(field)
        setattr(obj, field, parse_datetime(value) if value else None)
    if isinstance(obj, CmsPost) and "event_date" in snapshot:
        obj.event_date = snapshot["event_date"] or None


def create_cms_revision(obj, user):
    revision_model = CMS_REVISION_MODELS.get(type(obj))
    if not revision_model:
        return None
    target_field = "page" if isinstance(obj, CmsPage) else "post"
    latest = revision_model.objects.filter(**{target_field: obj}).aggregate(
        Max("version")
    )["version__max"] or 0
    return revision_model.objects.create(
        institution_id=obj.institution_id,
        created_by=user,
        updated_by=user,
        version=latest + 1,
        snapshot=cms_snapshot(obj),
        **{target_field: obj},
    )


BASE = [
    IsAuthenticatedAndActive,
    HasInstitutionContext,
    HasActiveInstitutionRole,
    HasModuleVerbPermission,
    IsInstitutionScoped,
    IsCampusScoped,
]


def log_cms_transition(obj, action, user, request, from_status):
    log_event(
        action,
        actor=user,
        target_type=type(obj).__name__,
        target_id=str(obj.id),
        institution_id=obj.institution_id,
        campus_id=getattr(user, "campus_id", None),
        change_summary={
            "slug": obj.slug,
            "title": obj.title,
            "from_status": from_status,
            "to_status": obj.status,
            "scheduled_publish_at": obj.scheduled_publish_at.isoformat()
            if obj.scheduled_publish_at
            else None,
        },
        request=request,
    )


def transition_cms(obj, target_status, user, request, action, publish=False):
    previous_status = obj.status
    obj.status = target_status
    if publish:
        publish_if_needed(obj)
    else:
        obj.published_at = None
    obj.scheduled_publish_at = None
    obj.updated_by = user
    obj.save(
        update_fields=[
            "status",
            "published_at",
            "scheduled_publish_at",
            "updated_by",
            "updated_at",
        ]
    )
    log_cms_transition(obj, action, user, request, previous_status)
    create_cms_revision(obj, user)
    return obj


class ScopedCmsViewSet(viewsets.ModelViewSet):
    permission_classes = BASE
    module = "cms"
    verb = "view"
    verb_map = {
        "create": "create",
        "update": "update",
        "partial_update": "update",
        "destroy": "delete_or_archive",
        "publish": "publish",
        "unpublish": "publish",
        "archive": "publish",
        "submit_for_review": "update",
        "approve": "publish",
        "reject": "publish",
        "history": "view",
        "revisions": "view",
        "restore_revision": "update",
        "schedule": "publish",
        "cancel_schedule": "publish",
    }

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        obj = self.get_object()
        entries = (
            AuditLog.objects.select_related("actor")
            .filter(
                target_type=type(obj).__name__,
                target_id=str(obj.id),
                institution_id=obj.institution_id,
            )
            .order_by("-created_at", "-sequence_number")
        )
        return Response(CmsHistorySerializer(entries, many=True).data)

    @action(detail=True, methods=["get"])
    def revisions(self, request, pk=None):
        obj = self.get_object()
        revision_model = CMS_REVISION_MODELS[type(obj)]
        target_field = "page" if isinstance(obj, CmsPage) else "post"
        entries = (
            revision_model.objects.select_related("created_by")
            .filter(**{target_field: obj}, institution_id=obj.institution_id)
            .order_by("-version")
        )
        serializer = CMS_REVISION_SERIALIZERS[revision_model]
        return Response(serializer(entries, many=True).data)

    @action(detail=True, methods=["post"], url_path=r"revisions/(?P<revision_id>[^/.]+)/restore")
    def restore_revision(self, request, pk=None, revision_id=None):
        obj = self.get_object()
        revision_model = CMS_REVISION_MODELS[type(obj)]
        target_field = "page" if isinstance(obj, CmsPage) else "post"
        try:
            revision = revision_model.objects.get(
                id=revision_id, institution_id=obj.institution_id, **{target_field: obj}
            )
        except revision_model.DoesNotExist:
            return Response({"detail": "Revision not found."}, status=status.HTTP_404_NOT_FOUND)
        previous_status = obj.status
        apply_cms_snapshot(obj, revision.snapshot)
        obj.updated_by = request.user
        obj.save()
        log_cms_transition(
            obj,
            f"cms.{'page' if isinstance(obj, CmsPage) else 'post'}.revision_restored",
            request.user,
            request,
            previous_status,
        )
        create_cms_revision(obj, request.user)
        return Response(self.get_serializer(obj).data)

    def schedule_content(self, request, pk, target_status, action, invalid_detail):
        obj = self.get_object()
        if obj.status not in {obj.Status.DRAFT, obj.Status.REVIEW, obj.Status.SCHEDULED}:
            return Response({"detail": invalid_detail}, status=status.HTTP_400_BAD_REQUEST)
        serializer = CmsScheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        scheduled_at = serializer.validated_data["scheduled_publish_at"]
        if scheduled_at <= timezone.now():
            return Response(
                {"scheduled_publish_at": "Must be a future timestamp."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        previous_status = obj.status
        obj.status = target_status
        obj.scheduled_publish_at = scheduled_at
        obj.published_at = None
        obj.updated_by = request.user
        obj.save(
            update_fields=[
                "status",
                "scheduled_publish_at",
                "published_at",
                "updated_by",
                "updated_at",
            ]
        )
        log_event(
            action,
            actor=request.user,
            target_type=type(obj).__name__,
            target_id=str(obj.id),
            institution_id=obj.institution_id,
            campus_id=getattr(request.user, "campus_id", None),
            change_summary={
                "slug": obj.slug,
                "title": obj.title,
                "from_status": previous_status,
                "to_status": obj.status,
                "scheduled_publish_at": scheduled_at.isoformat(),
            },
            request=request,
        )
        create_cms_revision(obj, request.user)
        return Response(self.get_serializer(obj).data)

    @action(detail=True, methods=["post"])
    def cancel_schedule(self, request, pk=None):
        obj = self.get_object()
        if obj.status != obj.Status.SCHEDULED:
            return Response(
                {"detail": "Only scheduled content can be unscheduled."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            self.get_serializer(
                transition_cms(
                    obj,
                    obj.Status.DRAFT,
                    request.user,
                    request,
                    f"cms.{'page' if isinstance(obj, CmsPage) else 'post'}.schedule_cancelled",
                )
            ).data
        )

    def review_decision(self, request, pk, target_status, action, invalid_detail):
        obj = self.get_object()
        if obj.status != obj.Status.REVIEW:
            return Response({"detail": invalid_detail}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            self.get_serializer(
                transition_cms(
                    obj,
                    target_status,
                    request.user,
                    request,
                    action,
                    publish=target_status == obj.Status.PUBLISHED,
                )
            ).data
        )

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        user = self.request.user
        qs = self.queryset
        if user.is_superuser:
            return qs
        return qs.filter(institution_id=user.institution_id)

    def perform_create(self, serializer):
        user = self.request.user
        extra = {"created_by": user, "updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
        obj = serializer.save(**extra)
        publish_if_needed(obj)
        if getattr(obj, "published_at", None):
            obj.save(update_fields=["published_at"])
        create_cms_revision(obj, user)

    def perform_update(self, serializer):
        user = self.request.user
        extra = {"updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
        obj = serializer.save(**extra)
        publish_if_needed(obj)
        if getattr(obj, "published_at", None):
            obj.save(update_fields=["published_at"])
        create_cms_revision(obj, user)


class CmsPageViewSet(ScopedCmsViewSet):
    queryset = CmsPage.objects.select_related("institution", "featured_media")
    serializer_class = CmsPageSerializer

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        obj = self.get_object()
        return Response(
            self.get_serializer(
                transition_cms(
                    obj,
                    CmsPage.Status.PUBLISHED,
                    request.user,
                    request,
                    "cms.page.published",
                    publish=True,
                )
            ).data
        )

    @action(detail=True, methods=["post"])
    def schedule(self, request, pk=None):
        return self.schedule_content(
            request,
            pk,
            CmsPage.Status.SCHEDULED,
            "cms.page.scheduled",
            "Only draft, review, or scheduled pages can be scheduled.",
        )

    @action(detail=True, methods=["post"])
    def submit_for_review(self, request, pk=None):
        obj = self.get_object()
        return Response(
            self.get_serializer(
                transition_cms(
                    obj,
                    CmsPage.Status.REVIEW,
                    request.user,
                    request,
                    "cms.page.submitted_for_review",
                )
            ).data
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self.review_decision(
            request,
            pk,
            CmsPage.Status.PUBLISHED,
            "cms.page.approved",
            "Only review pages can be approved.",
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self.review_decision(
            request,
            pk,
            CmsPage.Status.DRAFT,
            "cms.page.rejected",
            "Only review pages can be rejected.",
        )

    @action(detail=True, methods=["post"])
    def unpublish(self, request, pk=None):
        obj = self.get_object()
        return Response(
            self.get_serializer(
                transition_cms(
                    obj,
                    CmsPage.Status.DRAFT,
                    request.user,
                    request,
                    "cms.page.unpublished",
                )
            ).data
        )

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        obj = self.get_object()
        return Response(
            self.get_serializer(
                transition_cms(
                    obj,
                    CmsPage.Status.ARCHIVED,
                    request.user,
                    request,
                    "cms.page.archived",
                )
            ).data
        )


class CmsPostViewSet(ScopedCmsViewSet):
    queryset = CmsPost.objects.select_related("institution", "featured_media")
    serializer_class = CmsPostSerializer

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        obj = self.get_object()
        return Response(
            self.get_serializer(
                transition_cms(
                    obj,
                    CmsPost.Status.PUBLISHED,
                    request.user,
                    request,
                    "cms.post.published",
                    publish=True,
                )
            ).data
        )

    @action(detail=True, methods=["post"])
    def schedule(self, request, pk=None):
        return self.schedule_content(
            request,
            pk,
            CmsPost.Status.SCHEDULED,
            "cms.post.scheduled",
            "Only draft, review, or scheduled posts can be scheduled.",
        )

    @action(detail=True, methods=["post"])
    def submit_for_review(self, request, pk=None):
        obj = self.get_object()
        return Response(
            self.get_serializer(
                transition_cms(
                    obj,
                    CmsPost.Status.REVIEW,
                    request.user,
                    request,
                    "cms.post.submitted_for_review",
                )
            ).data
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self.review_decision(
            request,
            pk,
            CmsPost.Status.PUBLISHED,
            "cms.post.approved",
            "Only review posts can be approved.",
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self.review_decision(
            request,
            pk,
            CmsPost.Status.DRAFT,
            "cms.post.rejected",
            "Only review posts can be rejected.",
        )

    @action(detail=True, methods=["post"])
    def unpublish(self, request, pk=None):
        obj = self.get_object()
        return Response(
            self.get_serializer(
                transition_cms(
                    obj,
                    CmsPost.Status.DRAFT,
                    request.user,
                    request,
                    "cms.post.unpublished",
                )
            ).data
        )

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        obj = self.get_object()
        return Response(
            self.get_serializer(
                transition_cms(
                    obj,
                    CmsPost.Status.ARCHIVED,
                    request.user,
                    request,
                    "cms.post.archived",
                )
            ).data
        )


class CmsMenuItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CmsMenuItem
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "created_by", "updated_by"]

    def validate_url(self, value):
        return validate_public_link(value)


class CmsHomeSectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CmsHomeSection
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at", "created_by", "updated_by"]

    def validate_link_url(self, value):
        return validate_public_link(value, allow_blank=True)


class CmsMenuItemViewSet(ScopedCmsViewSet):
    queryset = CmsMenuItem.objects.select_related("institution")
    serializer_class = CmsMenuItemSerializer


class CmsHomeSectionViewSet(ScopedCmsViewSet):
    queryset = CmsHomeSection.objects.select_related("institution")
    serializer_class = CmsHomeSectionSerializer


class CmsRedirectViewSet(viewsets.ModelViewSet):
    permission_classes = BASE
    module = "cms"
    verb = "view"
    verb_map = {
        "create": "create",
        "update": "update",
        "partial_update": "update",
        "destroy": "delete_or_archive",
    }
    queryset = CmsRedirect.objects.select_related("institution")
    serializer_class = CmsRedirectSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        user = self.request.user
        qs = self.queryset
        if user.is_superuser:
            return qs
        return qs.filter(institution_id=user.institution_id)

    def perform_create(self, serializer):
        user = self.request.user
        extra = {"created_by": user, "updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
        serializer.save(**extra)

    def perform_update(self, serializer):
        user = self.request.user
        extra = {"updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
        serializer.save(**extra)


class CmsMediaAssetViewSet(viewsets.ModelViewSet):
    permission_classes = BASE
    module = "cms"
    verb = "view"
    verb_map = {
        "create": "create",
        "update": "update",
        "partial_update": "update",
        "destroy": "delete_or_archive",
    }
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    queryset = CmsMediaAsset.objects.select_related("institution", "created_by")
    serializer_class = CmsMediaAssetSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        user = self.request.user
        qs = self.queryset
        if user.is_superuser:
            return qs
        return qs.filter(institution_id=user.institution_id)

    def perform_create(self, serializer):
        uploaded = serializer.validated_data["file"]
        original_name = uploaded.name
        try:
            name, content_type, size = prepare_document_upload(uploaded)
        except ValueError as exc:
            raise serializers.ValidationError({"file": str(exc)}) from exc
        uploaded.name = name
        scan = scan_document(uploaded, "private_documents")
        user = self.request.user
        extra = {
            "created_by": user,
            "updated_by": user,
            "original_name": original_name,
            "content_type": content_type,
            "size": size,
        }
        if not user.is_superuser:
            extra["institution"] = user.institution
        obj = serializer.save(**extra)
        log_event(
            "cms.media.uploaded",
            actor=user,
            target_type="CmsMediaAsset",
            target_id=str(obj.id),
            institution_id=obj.institution_id,
            campus_id=getattr(user, "campus_id", None),
            change_summary={"title": obj.title, "original_name": original_name},
            metadata={"scan": scan, "size_bytes": size},
            request=self.request,
        )

    def perform_update(self, serializer):
        obj = serializer.instance
        was_public = obj.is_public
        user = self.request.user
        extra = {"updated_by": user}
        if not user.is_superuser:
            extra["institution"] = user.institution
        obj = serializer.save(**extra)
        if was_public != obj.is_public:
            log_event(
                "cms.media.visibility_updated",
                actor=user,
                target_type="CmsMediaAsset",
                target_id=str(obj.id),
                institution_id=obj.institution_id,
                campus_id=getattr(user, "campus_id", None),
                change_summary={
                    "title": obj.title,
                    "from_is_public": was_public,
                    "to_is_public": obj.is_public,
                },
                request=self.request,
            )

    def perform_destroy(self, obj):
        stored_name = obj.file.name
        storage = obj.file.storage
        log_event(
            "cms.media.deleted",
            actor=self.request.user,
            target_type="CmsMediaAsset",
            target_id=str(obj.id),
            institution_id=obj.institution_id,
            campus_id=getattr(self.request.user, "campus_id", None),
            change_summary={"title": obj.title, "original_name": obj.original_name},
            request=self.request,
        )
        super().perform_destroy(obj)
        storage.delete(stored_name)


class PublicCmsViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PublicRateThrottle]

    def _institution_id(self, request):
        return request.query_params.get("institution")

    @action(detail=False, methods=["get"], url_path="sitemap")
    def sitemap(self, request):
        inst = self._institution_id(request)
        query = {"institution": inst} if inst else {}
        entries = [(cms_public_url(request, "/public/site"), None)]

        page_qs = CmsPage.objects.filter(
            status=CmsPage.Status.PUBLISHED, is_public=True
        )
        if inst:
            page_qs = page_qs.filter(institution_id=inst)
        for page in page_qs.order_by("slug")[:100]:
            page_query = {"path": f"/pages/{page.slug}", **query}
            url = cms_public_url(
                request, f"/public/site?{urlencode(page_query)}"
            )
            entries.append((url, page.published_at))

        post_qs = CmsPost.objects.filter(status=CmsPost.Status.PUBLISHED)
        if inst:
            post_qs = post_qs.filter(institution_id=inst)
        for post in post_qs.order_by("slug")[:100]:
            post_query = {"path": f"/posts/{post.slug}", **query}
            url = cms_public_url(
                request, f"/public/site?{urlencode(post_query)}"
            )
            entries.append((url, post.published_at))

        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        ]
        for url, lastmod in entries:
            lines.append("  <url>")
            lines.append(f"    <loc>{escape(url)}</loc>")
            if lastmod:
                lines.append(f"    <lastmod>{lastmod.date().isoformat()}</lastmod>")
            lines.append("  </url>")
        lines.append("</urlset>")
        return Response("\n".join(lines), content_type="application/xml")

    @action(detail=False, methods=["get"], url_path="feed")
    def feed(self, request):
        inst = self._institution_id(request)
        query = {"institution": inst} if inst else {}
        qs = CmsPost.objects.filter(status=CmsPost.Status.PUBLISHED)
        if inst:
            qs = qs.filter(institution_id=inst)
        channel_link = cms_public_url(request, "/public/site")
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<rss version="2.0">',
            "  <channel>",
            "    <title>School CMS Posts</title>",
            f"    <link>{escape(channel_link)}</link>",
            "    <description>Published CMS posts</description>",
        ]
        for post in qs.order_by("-published_at", "-created_at")[:100]:
            post_query = {"path": f"/posts/{post.slug}", **query}
            url = cms_public_url(request, f"/public/site?{urlencode(post_query)}")
            description = post.excerpt or post.body
            lines.append("    <item>")
            lines.append(f"      <title>{escape(post.title)}</title>")
            lines.append(f"      <link>{escape(url)}</link>")
            lines.append(f"      <guid>{escape(url)}</guid>")
            lines.append(f"      <description>{escape(description)}</description>")
            if post.published_at:
                pub_date = post.published_at.strftime("%a, %d %b %Y %H:%M:%S %z")
                lines.append(f"      <pubDate>{pub_date}</pubDate>")
            lines.append("    </item>")
        lines.extend(["  </channel>", "</rss>"])
        return Response("\n".join(lines), content_type="application/rss+xml")

    @action(detail=False, methods=["get"], url_path="pages")
    def pages(self, request):
        qs = CmsPage.objects.select_related("featured_media").filter(
            status=CmsPage.Status.PUBLISHED, is_public=True
        )
        inst = self._institution_id(request)
        if inst:
            qs = qs.filter(institution_id=inst)
        data = [
            {
                "slug": p.slug,
                "title": p.title,
                "body": p.body,
                "published_at": p.published_at,
                "seo_title": p.seo_title or p.title,
                "meta_description": p.meta_description,
                "og_title": p.og_title or p.title,
                "og_description": p.og_description or p.meta_description,
                "og_image_url": p.og_image_url,
                "featured_media": public_media_payload(p.featured_media, p.institution_id),
            }
            for p in qs[:100]
        ]
        return Response(data)

    @action(detail=False, methods=["get"], url_path="posts")
    def posts(self, request):
        qs = CmsPost.objects.select_related("featured_media").filter(
            status=CmsPost.Status.PUBLISHED
        )
        inst = self._institution_id(request)
        if inst:
            qs = qs.filter(institution_id=inst)
        kind = request.query_params.get("kind")
        if kind:
            qs = qs.filter(kind=kind)
        data = [
            {
                "slug": p.slug,
                "title": p.title,
                "excerpt": p.excerpt,
                "body": p.body,
                "kind": p.kind,
                "published_at": p.published_at,
                "event_date": p.event_date,
                "seo_title": p.seo_title or p.title,
                "meta_description": p.meta_description or p.excerpt,
                "og_title": p.og_title or p.title,
                "og_description": p.og_description or p.meta_description or p.excerpt,
                "og_image_url": p.og_image_url,
                "featured_media": public_media_payload(p.featured_media, p.institution_id),
            }
            for p in qs[:100]
        ]
        return Response(data)

    @action(detail=False, methods=["get"], url_path="media")
    def media(self, request):
        qs = CmsMediaAsset.objects.filter(
            is_public=True, content_type__in=PUBLIC_MEDIA_CONTENT_TYPES
        )
        inst = self._institution_id(request)
        if inst:
            qs = qs.filter(institution_id=inst)
        data = [
            {
                "id": str(m.id),
                "title": m.title,
                "alt_text": m.alt_text,
                "content_type": m.content_type,
                "src": f"/cms/public/media/{m.id}/content/",
            }
            for m in qs.order_by("-created_at")[:100]
        ]
        return Response(data)

    @action(
        detail=False,
        methods=["get"],
        url_path=r"media/(?P<pk>[^/.]+)/content",
    )
    def media_content(self, request, pk=None):
        try:
            UUID(str(pk))
        except ValueError:
            return Response({"detail": "Media not found."}, status=404)
        qs = CmsMediaAsset.objects.filter(
            id=pk, is_public=True, content_type__in=PUBLIC_MEDIA_CONTENT_TYPES
        )
        inst = self._institution_id(request)
        if inst:
            qs = qs.filter(institution_id=inst)
        obj = qs.first()
        if not obj:
            return Response({"detail": "Media not found."}, status=404)
        try:
            handle = obj.file.storage.open(obj.file.name, "rb")
        except (OSError, ValueError):
            return Response({"detail": "Media not found."}, status=404)
        response = FileResponse(handle, content_type=obj.content_type)
        response["Cache-Control"] = "public, max-age=3600"
        response["X-Content-Type-Options"] = "nosniff"
        if obj.content_type in PUBLIC_DOCUMENT_CONTENT_TYPES:
            filename = re.sub(r"[\\/]", "_", obj.original_name or "document.pdf")
            safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename).strip("._") or "document.pdf"
            if not safe_name.lower().endswith(".pdf"):
                safe_name += ".pdf"
            response["Content-Disposition"] = f'attachment; filename="{safe_name}"'
            response["Content-Security-Policy"] = "sandbox"
        return response

    @action(detail=False, methods=["get"], url_path="redirects")
    def redirects(self, request):
        from_path = request.query_params.get("path", "")
        if not from_path.startswith("/") or from_path.startswith("//"):
            return Response({"detail": "Provide an absolute internal path."}, status=400)
        qs = CmsRedirect.objects.filter(from_path=from_path)
        inst = self._institution_id(request)
        if inst:
            qs = qs.filter(institution_id=inst)
        obj = qs.first()
        if not obj:
            return Response({"detail": "Redirect not found."}, status=404)
        return Response(
            {
                "from_path": obj.from_path,
                "to_path": obj.to_path,
                "is_permanent": obj.is_permanent,
            }
        )

    @action(detail=False, methods=["get"], url_path="menu")
    def menu(self, request):
        qs = CmsMenuItem.objects.filter(is_public=True, is_active=True)
        inst = self._institution_id(request)
        if inst:
            qs = qs.filter(institution_id=inst)
        data = [{"label": m.label, "url": m.url, "order": m.order} for m in qs[:100]]
        return Response(data)

    @action(detail=False, methods=["get"], url_path="home-sections")
    def home_sections(self, request):
        qs = CmsHomeSection.objects.filter(is_public=True, is_active=True)
        inst = self._institution_id(request)
        if inst:
            qs = qs.filter(institution_id=inst)
        data = [
            {
                "title": s.title,
                "body": s.body,
                "link_label": s.link_label,
                "link_url": s.link_url,
                "order": s.order,
            }
            for s in qs[:100]
        ]
        return Response(data)


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([PublicRateThrottle])
def cms_robots(request):
    sitemap_url = cms_public_url(request, "/api/v1/cms/public/sitemap/")
    content = "\n".join(
        [
            "User-agent: *",
            "Disallow: /admin/",
            "Disallow: /api/docs/",
            "Disallow: /api/schema/",
            "Disallow: /api/v1/auth/",
            "Disallow: /api/v1/cms/pages/",
            "Disallow: /api/v1/cms/posts/",
            "Disallow: /api/v1/cms/menu-items/",
            "Disallow: /api/v1/cms/redirects/",
            "Disallow: /api/v1/cms/public/pages/",
            "Disallow: /api/v1/cms/public/posts/",
            "Disallow: /api/v1/cms/public/menu/",
            "Disallow: /api/v1/cms/public/redirects/",
            "Disallow: /api/v1/cms/public/home-sections/",
            "Disallow: /api/v1/cms/public/media/",
            "Allow: /",
            f"Sitemap: {sitemap_url}",
        ]
    )
    return Response(content, content_type="text/plain; charset=utf-8")
