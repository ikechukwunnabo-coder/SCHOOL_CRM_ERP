from django.db import models
from django.utils import timezone

from apps.core.models import AuditableModel, InstitutionScopedModel
from apps.core.storage import private_document_storage


class CmsPage(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        REVIEW = "review", "Review"
        SCHEDULED = "scheduled", "Scheduled"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    slug = models.SlugField(max_length=120)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    scheduled_publish_at = models.DateTimeField(null=True, blank=True)
    is_public = models.BooleanField(default=True)
    featured_media = models.ForeignKey(
        "CmsMediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="featured_pages",
    )
    seo_title = models.CharField(max_length=255, blank=True)
    meta_description = models.TextField(blank=True)
    og_title = models.CharField(max_length=255, blank=True)
    og_description = models.TextField(blank=True)
    og_image_url = models.URLField(blank=True)

    class Meta:
        ordering = ["title"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "slug"], name="uq_cms_page_slug")
        ]

    def __str__(self):
        return self.title


class CmsPost(InstitutionScopedModel, AuditableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        REVIEW = "review", "Review"
        SCHEDULED = "scheduled", "Scheduled"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    class Kind(models.TextChoices):
        NEWS = "news", "News"
        EVENT = "event", "Event"
        NOTICE = "notice", "Notice"

    slug = models.SlugField(max_length=120)
    title = models.CharField(max_length=200)
    excerpt = models.TextField(blank=True)
    body = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.NEWS)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    scheduled_publish_at = models.DateTimeField(null=True, blank=True)
    event_date = models.DateField(null=True, blank=True)
    featured_media = models.ForeignKey(
        "CmsMediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="featured_posts",
    )
    seo_title = models.CharField(max_length=255, blank=True)
    meta_description = models.TextField(blank=True)
    og_title = models.CharField(max_length=255, blank=True)
    og_description = models.TextField(blank=True)
    og_image_url = models.URLField(blank=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["institution", "slug"], name="uq_cms_post_slug")
        ]


class CmsPageRevision(InstitutionScopedModel, AuditableModel):
    page = models.ForeignKey(CmsPage, on_delete=models.CASCADE, related_name="revisions")
    version = models.PositiveIntegerField()
    snapshot = models.JSONField(default=dict)

    class Meta:
        ordering = ["-version"]
        constraints = [
            models.UniqueConstraint(fields=["page", "version"], name="uq_cms_page_revision_version")
        ]

    def __str__(self):
        return f"{self.page.title} v{self.version}"


class CmsPostRevision(InstitutionScopedModel, AuditableModel):
    post = models.ForeignKey(CmsPost, on_delete=models.CASCADE, related_name="revisions")
    version = models.PositiveIntegerField()
    snapshot = models.JSONField(default=dict)

    class Meta:
        ordering = ["-version"]
        constraints = [
            models.UniqueConstraint(fields=["post", "version"], name="uq_cms_post_revision_version")
        ]

    def __str__(self):
        return f"{self.post.title} v{self.version}"


class CmsMenuItem(InstitutionScopedModel, AuditableModel):
    label = models.CharField(max_length=120)
    url = models.CharField(max_length=255)
    order = models.PositiveIntegerField(default=0)
    is_public = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "label"]


class CmsRedirect(InstitutionScopedModel, AuditableModel):
    from_path = models.CharField(max_length=500)
    to_path = models.CharField(max_length=500)
    is_permanent = models.BooleanField(default=True)

    class Meta:
        ordering = ["from_path"]
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "from_path"], name="uq_cms_redirect_from_path"
            )
        ]

    def __str__(self):
        return f"{self.from_path} -> {self.to_path}"


class CmsHomeSection(InstitutionScopedModel, AuditableModel):
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    link_label = models.CharField(max_length=120, blank=True)
    link_url = models.CharField(max_length=500, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_public = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "title"]

    def __str__(self):
        return self.title


class CmsMediaAsset(InstitutionScopedModel, AuditableModel):
    title = models.CharField(max_length=200)
    file = models.FileField(
        storage=private_document_storage,
        upload_to="cms/media/%Y/%m/",
        max_length=500,
    )
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=120)
    size = models.PositiveBigIntegerField(default=0)
    is_public = models.BooleanField(default=False)
    alt_text = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


def publish_if_needed(obj):
    status = getattr(obj, "status", None)
    published_at = getattr(obj, "published_at", None)
    status_choices = getattr(obj, "Status", None)
    published = getattr(status_choices, "PUBLISHED", None)
    if (
        status is not None
        and published is not None
        and status == published
        and published_at is None
    ):
        obj.published_at = timezone.now()
