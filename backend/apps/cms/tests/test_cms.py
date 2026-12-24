from datetime import timedelta

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.cms.models import (
    CmsHomeSection,
    CmsMediaAsset,
    CmsPage,
    CmsPageRevision,
    CmsPost,
    CmsPostRevision,
    CmsRedirect,
)
from apps.cms.tasks import publish_due_content
from apps.permissions.models import Role, UserRole
from apps.permissions.roles import PARENT_GUARDIAN, SUPER_ADMIN


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def base(db):
    from apps.institutions.models import Campus, Institution

    inst = Institution.objects.create(code="CMS", name="CMS Inst")
    campus = Campus.objects.create(institution=inst, code="MAIN", name="Main")
    User = get_user_model()
    admin = User.objects.create_user(
        email="cms-admin@test.com", password="pass12345", institution=inst, campus=campus
    )
    parent = User.objects.create_user(
        email="cms-parent@test.com", password="pass12345", institution=inst, campus=campus
    )
    Role.objects.get_or_create(name=SUPER_ADMIN, defaults={"is_system": True})
    Role.objects.get_or_create(name=PARENT_GUARDIAN, defaults={"is_system": True})
    UserRole.objects.create(user=admin, role=Role.objects.get(name=SUPER_ADMIN))
    UserRole.objects.create(user=parent, role=Role.objects.get(name=PARENT_GUARDIAN))
    return inst, admin, parent


@pytest.mark.django_db
def test_cms_page_create_denies_parent(api_client, base):
    inst, _, parent = base
    api_client.force_authenticate(parent)
    r = api_client.post(
        "/api/v1/cms/pages/",
        {"institution": str(inst.id), "slug": "home", "title": "Home"},
        format="json",
    )
    assert r.status_code in {403, 404}


@pytest.mark.django_db
def test_cms_page_create_allows_admin(api_client, base):
    inst, admin, _ = base
    api_client.force_authenticate(admin)
    r = api_client.post(
        "/api/v1/cms/pages/",
        {"institution": str(inst.id), "slug": "home", "title": "Home", "status": "draft"},
        format="json",
    )
    assert r.status_code == 201


@pytest.mark.django_db
def test_public_cms_pages_only_published(api_client, base):
    inst, _, _ = base
    CmsPage.objects.create(
        institution=inst, slug="draft", title="Draft", status=CmsPage.Status.DRAFT
    )
    CmsPage.objects.create(
        institution=inst,
        slug="pub",
        title="Pub",
        status=CmsPage.Status.PUBLISHED,
        is_public=True,
    )
    r = api_client.get(f"/api/v1/cms/public/pages/?institution={inst.id}")
    assert r.status_code == 200
    slugs = [p["slug"] for p in r.data]
    assert "pub" in slugs
    assert "draft" not in slugs

@pytest.mark.django_db
def test_cms_page_publish_requires_permission(api_client, base):
    inst, _, parent = base
    page = CmsPage.objects.create(
        institution=inst, slug="x", title="X", status=CmsPage.Status.DRAFT
    )
    api_client.force_authenticate(parent)
    r = api_client.post(f"/api/v1/cms/pages/{page.id}/publish/")
    assert r.status_code in {403, 404}


@pytest.mark.django_db
def test_public_cms_posts_only_published(api_client, base):
    inst, _, _ = base
    from apps.cms.models import CmsPost
    CmsPost.objects.create(institution=inst, slug="d", title="D", status=CmsPost.Status.DRAFT)
    CmsPost.objects.create(institution=inst, slug="p", title="P", status=CmsPost.Status.PUBLISHED)
    r = api_client.get(f"/api/v1/cms/public/posts/?institution={inst.id}")
    assert r.status_code == 200
    slugs = [p["slug"] for p in r.data]
    assert slugs == ["p"]


@pytest.mark.django_db
def test_cms_page_and_post_unpublish_archive_require_permission(api_client, base):
    inst, admin, parent = base
    now = timezone.now()
    page = CmsPage.objects.create(
        institution=inst,
        slug="lifecycle-page",
        title="Lifecycle page",
        status=CmsPage.Status.PUBLISHED,
        published_at=now,
    )
    post = CmsPost.objects.create(
        institution=inst,
        slug="lifecycle-post",
        title="Lifecycle post",
        status=CmsPost.Status.PUBLISHED,
        published_at=now,
    )

    api_client.force_authenticate(admin)
    page_unpublish = api_client.post(f"/api/v1/cms/pages/{page.id}/unpublish/")
    assert page_unpublish.status_code == 200
    assert page_unpublish.data["status"] == CmsPage.Status.DRAFT
    assert page_unpublish.data["published_at"] is None
    page_archive = api_client.post(f"/api/v1/cms/pages/{page.id}/archive/")
    assert page_archive.status_code == 200
    assert page_archive.data["status"] == CmsPage.Status.ARCHIVED

    post_unpublish = api_client.post(f"/api/v1/cms/posts/{post.id}/unpublish/")
    assert post_unpublish.status_code == 200
    assert post_unpublish.data["status"] == CmsPost.Status.DRAFT
    assert post_unpublish.data["published_at"] is None
    post_archive = api_client.post(f"/api/v1/cms/posts/{post.id}/archive/")
    assert post_archive.status_code == 200
    assert post_archive.data["status"] == CmsPost.Status.ARCHIVED

    page.refresh_from_db()
    post.refresh_from_db()
    assert page.status == CmsPage.Status.ARCHIVED
    assert post.status == CmsPost.Status.ARCHIVED

    api_client.force_authenticate(parent)
    assert api_client.post(f"/api/v1/cms/pages/{page.id}/unpublish/").status_code in {403, 404}
    assert api_client.post(f"/api/v1/cms/posts/{post.id}/archive/").status_code in {403, 404}


@pytest.mark.django_db
def test_cms_page_and_post_submit_for_review_require_permission(api_client, base):
    inst, admin, parent = base
    page = CmsPage.objects.create(
        institution=inst,
        slug="review-page",
        title="Review page",
        status=CmsPage.Status.DRAFT,
        published_at=timezone.now(),
    )
    post = CmsPost.objects.create(
        institution=inst,
        slug="review-post",
        title="Review post",
        status=CmsPost.Status.DRAFT,
        published_at=timezone.now(),
    )

    api_client.force_authenticate(admin)
    page_review = api_client.post(f"/api/v1/cms/pages/{page.id}/submit_for_review/")
    assert page_review.status_code == 200
    assert page_review.data["status"] == CmsPage.Status.REVIEW
    assert page_review.data["published_at"] is None
    post_review = api_client.post(f"/api/v1/cms/posts/{post.id}/submit_for_review/")
    assert post_review.status_code == 200
    assert post_review.data["status"] == CmsPost.Status.REVIEW
    assert post_review.data["published_at"] is None

    page.refresh_from_db()
    post.refresh_from_db()
    assert page.status == CmsPage.Status.REVIEW
    assert post.status == CmsPost.Status.REVIEW

    api_client.force_authenticate(parent)
    page_denied = api_client.post(f"/api/v1/cms/pages/{page.id}/submit_for_review/")
    post_denied = api_client.post(f"/api/v1/cms/posts/{post.id}/submit_for_review/")
    assert page_denied.status_code in {403, 404}
    assert post_denied.status_code in {403, 404}


@pytest.mark.django_db
def test_cms_review_decisions_require_review_state_and_permission(api_client, base):
    inst, admin, parent = base
    now = timezone.now()
    approve_page = CmsPage.objects.create(
        institution=inst,
        slug="approve-page",
        title="Approve page",
        status=CmsPage.Status.REVIEW,
    )
    approve_post = CmsPost.objects.create(
        institution=inst,
        slug="approve-post",
        title="Approve post",
        status=CmsPost.Status.REVIEW,
    )
    reject_page = CmsPage.objects.create(
        institution=inst,
        slug="reject-page",
        title="Reject page",
        status=CmsPage.Status.REVIEW,
        published_at=now,
    )
    reject_post = CmsPost.objects.create(
        institution=inst,
        slug="reject-post",
        title="Reject post",
        status=CmsPost.Status.REVIEW,
        published_at=now,
    )
    draft_page = CmsPage.objects.create(
        institution=inst,
        slug="draft-page",
        title="Draft page",
        status=CmsPage.Status.DRAFT,
    )
    draft_post = CmsPost.objects.create(
        institution=inst,
        slug="draft-post",
        title="Draft post",
        status=CmsPost.Status.DRAFT,
    )

    api_client.force_authenticate(admin)
    page_approved = api_client.post(f"/api/v1/cms/pages/{approve_page.id}/approve/")
    assert page_approved.status_code == 200
    assert page_approved.data["status"] == CmsPage.Status.PUBLISHED
    assert page_approved.data["published_at"] is not None
    post_approved = api_client.post(f"/api/v1/cms/posts/{approve_post.id}/approve/")
    assert post_approved.status_code == 200
    assert post_approved.data["status"] == CmsPost.Status.PUBLISHED
    assert post_approved.data["published_at"] is not None

    page_rejected = api_client.post(f"/api/v1/cms/pages/{reject_page.id}/reject/")
    assert page_rejected.status_code == 200
    assert page_rejected.data["status"] == CmsPage.Status.DRAFT
    assert page_rejected.data["published_at"] is None
    post_rejected = api_client.post(f"/api/v1/cms/posts/{reject_post.id}/reject/")
    assert post_rejected.status_code == 200
    assert post_rejected.data["status"] == CmsPost.Status.DRAFT
    assert post_rejected.data["published_at"] is None

    assert api_client.post(f"/api/v1/cms/pages/{draft_page.id}/approve/").status_code == 400
    assert api_client.post(f"/api/v1/cms/posts/{draft_post.id}/reject/").status_code == 400

    for action in (
        "cms.page.approved",
        "cms.page.rejected",
        "cms.post.approved",
        "cms.post.rejected",
    ):
        assert AuditLog.objects.filter(action=action).exists()

    api_client.force_authenticate(parent)
    page_denied = api_client.post(f"/api/v1/cms/pages/{approve_page.id}/approve/")
    post_denied = api_client.post(f"/api/v1/cms/posts/{reject_post.id}/reject/")
    assert page_denied.status_code in {403, 404}
    assert post_denied.status_code in {403, 404}


@pytest.mark.django_db
def test_cms_history_exposes_scoped_lifecycle_entries(api_client, base):
    inst, admin, parent = base
    page = CmsPage.objects.create(
        institution=inst, slug="history-page", title="History page", status=CmsPage.Status.DRAFT
    )
    other_page = CmsPage.objects.create(
        institution=inst, slug="other-page", title="Other page", status=CmsPage.Status.DRAFT
    )
    post = CmsPost.objects.create(
        institution=inst, slug="history-post", title="History post", status=CmsPost.Status.DRAFT
    )

    api_client.force_authenticate(admin)
    assert api_client.post(f"/api/v1/cms/pages/{page.id}/submit_for_review/").status_code == 200
    assert api_client.post(f"/api/v1/cms/pages/{page.id}/approve/").status_code == 200
    assert api_client.post(f"/api/v1/cms/pages/{other_page.id}/publish/").status_code == 200
    assert api_client.post(f"/api/v1/cms/posts/{post.id}/submit_for_review/").status_code == 200
    assert api_client.post(f"/api/v1/cms/posts/{post.id}/reject/").status_code == 200

    page_history = api_client.get(f"/api/v1/cms/pages/{page.id}/history/")
    assert page_history.status_code == 200
    page_actions = [entry["action"] for entry in page_history.data]
    assert set(page_actions) == {"cms.page.submitted_for_review", "cms.page.approved"}
    assert all(entry["actor_email"] == admin.email for entry in page_history.data)
    assert all("from_status" in entry["change_summary"] for entry in page_history.data)

    post_history = api_client.get(f"/api/v1/cms/posts/{post.id}/history/")
    assert post_history.status_code == 200
    assert {entry["action"] for entry in post_history.data} == {
        "cms.post.submitted_for_review",
        "cms.post.rejected",
    }

    api_client.force_authenticate(parent)
    assert api_client.get(f"/api/v1/cms/pages/{page.id}/history/").status_code in {403, 404}


@pytest.mark.django_db
def test_cms_revisions_snapshot_content_and_scope(api_client, base):
    inst, admin, parent = base
    api_client.force_authenticate(admin)

    created = api_client.post(
        "/api/v1/cms/pages/",
        {
            "institution": str(inst.id),
            "slug": "revision-page",
            "title": "Revision page",
            "body": "Original body",
            "status": "draft",
        },
        format="json",
    )
    assert created.status_code == 201
    page = CmsPage.objects.get(slug="revision-page")
    first_revision = CmsPageRevision.objects.get(page=page, version=1)
    assert first_revision.institution_id == inst.id
    assert first_revision.snapshot["title"] == "Revision page"
    assert first_revision.snapshot["body"] == "Original body"
    assert first_revision.snapshot["status"] == "draft"

    updated = api_client.patch(
        f"/api/v1/cms/pages/{page.id}/",
        {"title": "Revision page v2", "body": "Updated body"},
        format="json",
    )
    assert updated.status_code == 200
    second_revision = CmsPageRevision.objects.get(page=page, version=2)
    assert second_revision.snapshot["title"] == "Revision page v2"
    assert second_revision.snapshot["body"] == "Updated body"

    submitted = api_client.post(f"/api/v1/cms/pages/{page.id}/submit_for_review/")
    assert submitted.status_code == 200
    assert CmsPageRevision.objects.filter(page=page).count() == 3
    assert CmsPageRevision.objects.get(page=page, version=3).snapshot["status"] == "review"

    created_post = api_client.post(
        "/api/v1/cms/posts/",
        {
            "institution": str(inst.id),
            "slug": "revision-post",
            "title": "Revision post",
            "excerpt": "Original excerpt",
            "body": "Original post body",
            "kind": "event",
            "status": "draft",
            "event_date": "2026-12-20",
        },
        format="json",
    )
    assert created_post.status_code == 201
    post = CmsPost.objects.get(slug="revision-post")
    api_client.patch(
        f"/api/v1/cms/posts/{post.id}/",
        {"excerpt": "Updated excerpt", "body": "Updated post body"},
        format="json",
    )
    post_revision = CmsPostRevision.objects.get(post=post, version=2)
    assert post_revision.snapshot["excerpt"] == "Updated excerpt"
    assert post_revision.snapshot["body"] == "Updated post body"
    assert post_revision.snapshot["event_date"] == "2026-12-20"

    page_revisions = api_client.get(f"/api/v1/cms/pages/{page.id}/revisions/")
    assert page_revisions.status_code == 200
    assert [entry["version"] for entry in page_revisions.data] == [3, 2, 1]
    assert all(entry["created_by_email"] == admin.email for entry in page_revisions.data)
    assert page_revisions.data[1]["snapshot"]["body"] == "Updated body"

    post_revisions = api_client.get(f"/api/v1/cms/posts/{post.id}/revisions/")
    assert post_revisions.status_code == 200
    assert [entry["version"] for entry in post_revisions.data] == [2, 1]

    api_client.force_authenticate(parent)
    assert api_client.get(f"/api/v1/cms/pages/{page.id}/revisions/").status_code in {403, 404}
    assert api_client.get(f"/api/v1/cms/posts/{post.id}/revisions/").status_code in {403, 404}


@pytest.mark.django_db
def test_cms_revision_restore_creates_new_snapshot_and_scopes_access(api_client, base):
    inst, admin, parent = base
    api_client.force_authenticate(admin)

    created = api_client.post(
        "/api/v1/cms/pages/",
        {
            "institution": str(inst.id),
            "slug": "restore-page",
            "title": "Original",
            "body": "Body 1",
            "status": "draft",
        },
        format="json",
    )
    assert created.status_code == 201
    page = CmsPage.objects.get(slug="restore-page")
    updated = api_client.patch(
        f"/api/v1/cms/pages/{page.id}/",
        {"title": "Updated", "body": "Body 2"},
        format="json",
    )
    assert updated.status_code == 200
    v1 = CmsPageRevision.objects.get(page=page, version=1)

    restored = api_client.post(f"/api/v1/cms/pages/{page.id}/revisions/{v1.id}/restore/")
    assert restored.status_code == 200
    page.refresh_from_db()
    assert page.title == "Original"
    assert page.body == "Body 1"
    assert CmsPageRevision.objects.filter(page=page).count() == 3
    latest = CmsPageRevision.objects.get(page=page, version=3)
    assert latest.snapshot["title"] == "Original"
    assert AuditLog.objects.filter(
        action="cms.page.revision_restored", target_id=str(page.id)
    ).exists()

    created_post = api_client.post(
        "/api/v1/cms/posts/",
        {
            "institution": str(inst.id),
            "slug": "restore-post",
            "title": "Post 1",
            "excerpt": "E1",
            "body": "B1",
            "kind": "news",
            "status": "draft",
        },
        format="json",
    )
    assert created_post.status_code == 201
    post = CmsPost.objects.get(slug="restore-post")
    updated_post = api_client.patch(
        f"/api/v1/cms/posts/{post.id}/",
        {"title": "Post 2", "excerpt": "E2"},
        format="json",
    )
    assert updated_post.status_code == 200
    post_v1 = CmsPostRevision.objects.get(post=post, version=1)
    restored_post = api_client.post(f"/api/v1/cms/posts/{post.id}/revisions/{post_v1.id}/restore/")
    assert restored_post.status_code == 200
    post.refresh_from_db()
    assert post.title == "Post 1"
    assert post.excerpt == "E1"
    assert CmsPostRevision.objects.filter(post=post).count() == 3

    api_client.force_authenticate(parent)
    denied = api_client.post(f"/api/v1/cms/pages/{page.id}/revisions/{v1.id}/restore/")
    assert denied.status_code in {403, 404}


@pytest.mark.django_db
def test_cms_schedule_requires_permission_and_future_timestamp(api_client, base):
    inst, admin, parent = base
    page = CmsPage.objects.create(
        institution=inst,
        slug="scheduled-page",
        title="Scheduled page",
        status=CmsPage.Status.DRAFT,
    )
    post = CmsPost.objects.create(
        institution=inst,
        slug="scheduled-post",
        title="Scheduled post",
        status=CmsPost.Status.DRAFT,
    )

    api_client.force_authenticate(parent)
    assert api_client.post(
        f"/api/v1/cms/pages/{page.id}/schedule/",
        {"scheduled_publish_at": (timezone.now() + timedelta(hours=1)).isoformat()},
        format="json",
    ).status_code in {403, 404}

    api_client.force_authenticate(admin)
    invalid = api_client.post(
        f"/api/v1/cms/pages/{page.id}/schedule/",
        {"scheduled_publish_at": (timezone.now() - timedelta(minutes=1)).isoformat()},
        format="json",
    )
    assert invalid.status_code == 400

    scheduled_at = timezone.now() + timedelta(hours=1)
    page_result = api_client.post(
        f"/api/v1/cms/pages/{page.id}/schedule/",
        {"scheduled_publish_at": scheduled_at.isoformat()},
        format="json",
    )
    assert page_result.status_code == 200
    assert page_result.data["status"] == CmsPage.Status.SCHEDULED
    assert page_result.data["scheduled_publish_at"] is not None
    assert page_result.data["published_at"] is None

    post_result = api_client.post(
        f"/api/v1/cms/posts/{post.id}/schedule/",
        {"scheduled_publish_at": scheduled_at.isoformat()},
        format="json",
    )
    assert post_result.status_code == 200
    assert post_result.data["status"] == CmsPost.Status.SCHEDULED

    page.refresh_from_db()
    post.refresh_from_db()
    assert page.status == CmsPage.Status.SCHEDULED
    assert post.status == CmsPost.Status.SCHEDULED
    assert AuditLog.objects.filter(action="cms.page.scheduled", target_id=str(page.id)).exists()
    assert AuditLog.objects.filter(action="cms.post.scheduled", target_id=str(post.id)).exists()
    assert CmsPageRevision.objects.get(page=page, version=1).snapshot["scheduled_publish_at"]
    assert CmsPostRevision.objects.get(post=post, version=1).snapshot["scheduled_publish_at"]

    cancelled = api_client.post(f"/api/v1/cms/pages/{page.id}/cancel_schedule/")
    assert cancelled.status_code == 200
    assert cancelled.data["status"] == CmsPage.Status.DRAFT
    page.refresh_from_db()
    assert page.scheduled_publish_at is None
    assert page.published_at is None


@pytest.mark.django_db
def test_cms_scheduled_publish_task_publishes_due_content(api_client, base):
    inst, admin, _ = base
    now = timezone.now()
    due_page = CmsPage.objects.create(
        institution=inst,
        slug="due-page",
        title="Due page",
        status=CmsPage.Status.SCHEDULED,
        scheduled_publish_at=now - timedelta(minutes=1),
    )
    future_page = CmsPage.objects.create(
        institution=inst,
        slug="future-page",
        title="Future page",
        status=CmsPage.Status.SCHEDULED,
        scheduled_publish_at=now + timedelta(hours=1),
    )
    due_post = CmsPost.objects.create(
        institution=inst,
        slug="due-post",
        title="Due post",
        status=CmsPost.Status.SCHEDULED,
        scheduled_publish_at=now - timedelta(minutes=1),
    )

    result = publish_due_content()
    assert result == {"count": 2}

    due_page.refresh_from_db()
    future_page.refresh_from_db()
    due_post.refresh_from_db()
    assert due_page.status == CmsPage.Status.PUBLISHED
    assert due_page.published_at is not None
    assert due_page.scheduled_publish_at is None
    assert future_page.status == CmsPage.Status.SCHEDULED
    assert due_post.status == CmsPost.Status.PUBLISHED
    assert AuditLog.objects.filter(
        action="cms.page.scheduled_published", target_id=str(due_page.id)
    ).exists()
    assert AuditLog.objects.filter(
        action="cms.post.scheduled_published", target_id=str(due_post.id)
    ).exists()
    assert CmsPageRevision.objects.filter(page=due_page).count() == 1
    assert admin is not None


def test_cms_scheduled_publish_is_on_beat_schedule():
    entry = settings.CELERY_BEAT_SCHEDULE["cms-publish-scheduled-content"]
    assert entry["task"] == "cms.publish_due_content"
    assert entry["schedule"].total_seconds() >= 60


@pytest.mark.django_db
def test_cms_seo_fields_are_persisted(api_client, base):
    inst, admin, _ = base
    api_client.force_authenticate(admin)
    r = api_client.post(
        "/api/v1/cms/pages/",
        {
            "institution": str(inst.id),
            "slug": "seo-page",
            "title": "SEO page",
            "body": "Body",
            "seo_title": "Admissions | School",
            "meta_description": "Admissions information",
            "og_title": "Join our school",
            "og_description": "Apply now",
            "og_image_url": "https://example.com/og.png",
        },
        format="json",
    )
    assert r.status_code == 201
    assert r.data["seo_title"] == "Admissions | School"
    assert r.data["meta_description"] == "Admissions information"
    assert r.data["og_image_url"] == "https://example.com/og.png"

    page = CmsPage.objects.get(slug="seo-page")
    assert page.og_title == "Join our school"
    assert page.og_description == "Apply now"
    assert CmsPageRevision.objects.get(page=page, version=1).snapshot["seo_title"] == (
        "Admissions | School"
    )


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
@pytest.mark.django_db
def test_public_cms_exposes_seo_metadata(api_client, base):
    inst, _, _ = base
    CmsPage.objects.create(
        institution=inst,
        slug="seo-page",
        title="SEO page",
        body="Body",
        status=CmsPage.Status.PUBLISHED,
        published_at=timezone.now(),
        meta_description="Public description",
        og_title="Public OG title",
    )
    r = api_client.get(
        "/api/v1/cms/public/pages/", {"institution": str(inst.id)}
    )
    assert r.status_code == 200
    row = r.data[0]
    assert row["seo_title"] == "SEO page"
    assert row["meta_description"] == "Public description"
    assert row["og_title"] == "Public OG title"
    assert row["og_description"] == "Public description"


@pytest.mark.django_db
def test_cms_redirect_admin_permissions_and_validation(api_client, base):
    inst, admin, parent = base
    api_client.force_authenticate(parent)
    denied = api_client.post(
        "/api/v1/cms/redirects/",
        {"institution": str(inst.id), "from_path": "/old", "to_path": "/welcome"},
        format="json",
    )
    assert denied.status_code in {403, 404}

    api_client.force_authenticate(admin)
    created = api_client.post(
        "/api/v1/cms/redirects/",
        {
            "institution": str(inst.id),
            "from_path": "/old",
            "to_path": "/welcome",
            "is_permanent": False,
        },
        format="json",
    )
    assert created.status_code == 201
    assert created.data["is_permanent"] is False
    assert CmsRedirect.objects.filter(institution=inst, from_path="/old").exists()

    invalid = api_client.post(
        "/api/v1/cms/redirects/",
        {"institution": str(inst.id), "from_path": "old", "to_path": "/welcome"},
        format="json",
    )
    assert invalid.status_code == 400

    same = api_client.post(
        "/api/v1/cms/redirects/",
        {"institution": str(inst.id), "from_path": "/same", "to_path": "/same"},
        format="json",
    )
    assert same.status_code == 400


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
@pytest.mark.django_db
def test_public_cms_redirect_lookup(api_client, base):
    inst, _, _ = base
    CmsRedirect.objects.create(
        institution=inst,
        from_path="/old-page",
        to_path="/welcome",
        is_permanent=False,
    )
    r = api_client.get(
        "/api/v1/cms/public/redirects/",
        {"path": "/old-page", "institution": str(inst.id)},
    )
    assert r.status_code == 200
    assert r.data == {
        "from_path": "/old-page",
        "to_path": "/welcome",
        "is_permanent": False,
    }

    missing = api_client.get(
        "/api/v1/cms/public/redirects/",
        {"path": "/missing", "institution": str(inst.id)},
    )
    assert missing.status_code == 404

    invalid = api_client.get("/api/v1/cms/public/redirects/", {"path": "old-page"})
    assert invalid.status_code == 400


@override_settings(
    CMS_PUBLIC_SITE_URL="https://school.example",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
@pytest.mark.django_db
def test_public_cms_sitemap_exposes_published_content(api_client, base):
    inst, _, _ = base
    CmsPage.objects.create(
        institution=inst,
        slug="welcome",
        title="Welcome",
        status=CmsPage.Status.PUBLISHED,
        is_public=True,
        published_at=timezone.now(),
    )
    CmsPage.objects.create(
        institution=inst,
        slug="private",
        title="Private",
        status=CmsPage.Status.PUBLISHED,
        is_public=False,
        published_at=timezone.now(),
    )
    CmsPage.objects.create(
        institution=inst,
        slug="draft",
        title="Draft",
        status=CmsPage.Status.DRAFT,
        is_public=True,
    )
    CmsPost.objects.create(
        institution=inst,
        slug="news",
        title="News",
        status=CmsPost.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    CmsPost.objects.create(
        institution=inst,
        slug="draft-news",
        title="Draft news",
        status=CmsPost.Status.DRAFT,
    )

    r = api_client.get(
        "/api/v1/cms/public/sitemap/", {"institution": str(inst.id)}
    )
    assert r.status_code == 200
    assert r["Content-Type"].startswith("application/xml")
    body = r.content.decode()
    assert "<urlset" in body
    assert "https://school.example/public/site?path=%2Fpages%2Fwelcome&amp;institution=" in body
    assert "https://school.example/public/site?path=%2Fposts%2Fnews&amp;institution=" in body
    assert "private" not in body
    assert "draft" not in body


@override_settings(
    CMS_PUBLIC_SITE_URL="",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
@pytest.mark.django_db
def test_public_cms_sitemap_falls_back_to_request_host(api_client):
    r = api_client.get("/api/v1/cms/public/sitemap/")
    assert r.status_code == 200
    assert "http://testserver/public/site" in r.content.decode()


@override_settings(
    CMS_PUBLIC_SITE_URL="https://school.example",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
@pytest.mark.django_db
def test_public_cms_feed_exposes_published_posts(api_client, base):
    inst, _, _ = base
    CmsPost.objects.create(
        institution=inst,
        slug="news",
        title="News",
        excerpt="News excerpt",
        body="Body",
        status=CmsPost.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    CmsPost.objects.create(
        institution=inst,
        slug="draft-news",
        title="Draft news",
        status=CmsPost.Status.DRAFT,
    )

    r = api_client.get("/api/v1/cms/public/feed/", {"institution": str(inst.id)})
    assert r.status_code == 200
    assert r["Content-Type"].startswith("application/rss+xml")
    body = r.content.decode()
    assert "<rss" in body
    assert "<title>News</title>" in body
    assert "https://school.example/public/site?path=%2Fposts%2Fnews&amp;institution=" in body
    assert "draft-news" not in body


@override_settings(
    CMS_PUBLIC_SITE_URL="https://school.example",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
def test_public_robots_txt_points_to_sitemap(api_client):
    r = api_client.get("/robots.txt")
    assert r.status_code == 200
    assert r["Content-Type"].startswith("text/plain")
    body = r.content.decode()
    assert "User-agent: *" in body
    assert "Disallow: /api/v1/auth/" in body
    assert "Disallow: /api/v1/cms/pages/" in body
    assert "Disallow: /api/v1/cms/public/posts/" in body
    assert "Disallow: /api/v1/cms/public/home-sections/" in body
    assert "Disallow: /api/v1/cms/public/media/" in body
    assert "Allow: /" in body
    assert "Sitemap: https://school.example/api/v1/cms/public/sitemap/" in body


@override_settings(
    CMS_PUBLIC_SITE_URL="",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
def test_public_robots_txt_falls_back_to_request_host(api_client):
    r = api_client.get("/robots.txt")
    assert r.status_code == 200
    assert "Sitemap: http://testserver/api/v1/cms/public/sitemap/" in r.content.decode()


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "private_documents": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "public_media": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
@pytest.mark.django_db
def test_cms_media_upload_is_scoped_and_audited(api_client, base):
    inst, admin, _ = base
    api_client.force_authenticate(admin)
    payload = b"%PDF-1.4 media"
    r = api_client.post(
        "/api/v1/cms/media/",
        {
            "title": "School notice",
            "file": SimpleUploadedFile("notice.pdf", payload, content_type="application/pdf"),
        },
        format="multipart",
    )
    assert r.status_code == 201
    assert "file" not in r.data
    assert r.data["original_name"] == "notice.pdf"
    assert r.data["content_type"] == "application/pdf"
    assert r.data["size"] == len(payload)
    asset = CmsMediaAsset.objects.get(id=r.data["id"])
    assert asset.institution_id == inst.id
    assert asset.created_by_id == admin.id
    assert asset.file.name.startswith("cms/media/")
    assert AuditLog.objects.filter(
        action="cms.media.uploaded", target_id=str(asset.id)
    ).exists()


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "private_documents": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "public_media": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
@pytest.mark.django_db
def test_cms_media_upload_rejects_unsupported_file_and_parent(api_client, base):
    _, admin, parent = base
    api_client.force_authenticate(admin)
    bad = api_client.post(
        "/api/v1/cms/media/",
        {
            "title": "Executable",
            "file": SimpleUploadedFile("bad.exe", b"MZ", content_type="application/octet-stream"),
        },
        format="multipart",
    )
    assert bad.status_code == 400
    api_client.force_authenticate(parent)
    denied = api_client.post(
        "/api/v1/cms/media/",
        {
            "title": "Parent upload",
            "file": SimpleUploadedFile("note.pdf", b"%PDF-1.4", content_type="application/pdf"),
        },
        format="multipart",
    )
    assert denied.status_code in {403, 404}


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "private_documents": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "public_media": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
@pytest.mark.django_db
def test_cms_media_delete_is_scoped_and_audited(api_client, base):
    from apps.institutions.models import Institution

    inst, admin, _ = base
    other = Institution.objects.create(code="OTHER", name="Other Inst")
    asset = CmsMediaAsset.objects.create(
        institution=inst,
        title="Own",
        file="cms/media/own.pdf",
        original_name="own.pdf",
        content_type="application/pdf",
        size=4,
    )
    foreign = CmsMediaAsset.objects.create(
        institution=other,
        title="Foreign",
        file="cms/media/foreign.pdf",
        original_name="foreign.pdf",
        content_type="application/pdf",
        size=6,
    )
    api_client.force_authenticate(admin)
    denied = api_client.delete(f"/api/v1/cms/media/{foreign.id}/")
    assert denied.status_code in {403, 404}
    r = api_client.delete(f"/api/v1/cms/media/{asset.id}/")
    assert r.status_code == 204
    assert not CmsMediaAsset.objects.filter(id=asset.id).exists()
    assert AuditLog.objects.filter(
        action="cms.media.deleted", target_id=str(asset.id)
    ).exists()


@pytest.mark.django_db
def test_cms_media_public_update_is_scoped_and_audited(api_client, base):
    from apps.institutions.models import Institution

    inst, admin, parent = base
    other = Institution.objects.create(code="OTHER3", name="Other Inst 3")
    asset = CmsMediaAsset.objects.create(
        institution=inst,
        title="Handbook",
        file="cms/media/handbook.pdf",
        original_name="handbook.pdf",
        content_type="application/pdf",
        size=4,
    )
    foreign = CmsMediaAsset.objects.create(
        institution=other,
        title="Foreign",
        file="cms/media/foreign.pdf",
        original_name="foreign.pdf",
        content_type="application/pdf",
        size=6,
    )
    api_client.force_authenticate(parent)
    denied = api_client.patch(
        f"/api/v1/cms/media/{asset.id}/", {"is_public": True}, format="json"
    )
    assert denied.status_code in {403, 404}

    api_client.force_authenticate(admin)
    foreign_denied = api_client.patch(
        f"/api/v1/cms/media/{foreign.id}/", {"is_public": True}, format="json"
    )
    assert foreign_denied.status_code in {403, 404}
    r = api_client.patch(
        f"/api/v1/cms/media/{asset.id}/",
        {"is_public": True, "alt_text": "School handbook"},
        format="json",
    )
    assert r.status_code == 200
    assert r.data["is_public"] is True
    assert r.data["alt_text"] == "School handbook"
    assert "file" not in r.data
    assert AuditLog.objects.filter(
        action="cms.media.visibility_updated", target_id=str(asset.id)
    ).exists()


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "private_documents": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "public_media": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
@pytest.mark.django_db
def test_public_cms_media_only_exposes_approved_public_assets(api_client, base):
    from apps.institutions.models import Institution

    inst, _, _ = base
    other = Institution.objects.create(code="OTHER4", name="Other Inst 4")

    def add_asset(institution, title, filename, content_type, payload, **fields):
        asset = CmsMediaAsset(
            institution=institution,
            title=title,
            file="",
            original_name=filename,
            content_type=content_type,
            size=len(payload),
            **fields,
        )
        asset.file.save(filename, ContentFile(payload), save=False)
        asset.save()
        return asset

    public = add_asset(
        inst,
        "Campus",
        "campus.png",
        "image/png",
        b"png-public",
        is_public=True,
        alt_text="Campus photo",
    )
    private = add_asset(
        inst,
        "Secret",
        "secret.png",
        "image/png",
        b"png-private",
        is_public=False,
    )
    document = add_asset(
        inst,
        "Bulletin",
        "bulletin.pdf",
        "application/pdf",
        b"pdf-public",
        is_public=True,
    )
    private_document = add_asset(
        inst,
        "Private bulletin",
        "private-bulletin.pdf",
        "application/pdf",
        b"pdf-private",
        is_public=False,
    )
    foreign = add_asset(
        other,
        "Other",
        "other.png",
        "image/png",
        b"png-other",
        is_public=True,
    )

    r = api_client.get("/api/v1/cms/public/media/", {"institution": str(inst.id)})
    assert r.status_code == 200
    assert [row["title"] for row in r.data] == ["Bulletin", "Campus"]
    assert r.data[0]["content_type"] == "application/pdf"
    assert r.data[0]["src"].endswith(
        f"/cms/public/media/{document.id}/content/"
    )
    assert r.data[1]["alt_text"] == "Campus photo"
    assert r.data[1]["src"].endswith(
        f"/cms/public/media/{public.id}/content/"
    )
    assert "file" not in r.data[0]
    assert "institution" not in r.data[0]

    content = api_client.get(f"/api/v1/cms/public/media/{public.id}/content/")
    assert content.status_code == 200
    assert content["Content-Type"].startswith("image/png")
    assert b"".join(content.streaming_content) == b"png-public"
    pdf = api_client.get(f"/api/v1/cms/public/media/{document.id}/content/")
    assert pdf.status_code == 200
    assert pdf["Content-Type"].startswith("application/pdf")
    assert pdf["Content-Disposition"] == 'attachment; filename="bulletin.pdf"'
    assert pdf["Content-Security-Policy"] == "sandbox"
    assert pdf["X-Content-Type-Options"] == "nosniff"
    assert b"".join(pdf.streaming_content) == b"pdf-public"
    assert api_client.get(
        f"/api/v1/cms/public/media/{private.id}/content/"
    ).status_code == 404
    assert api_client.get(
        f"/api/v1/cms/public/media/{private_document.id}/content/"
    ).status_code == 404
    assert api_client.get(
        f"/api/v1/cms/public/media/{foreign.id}/content/",
        {"institution": str(inst.id)},
    ).status_code == 404


STORAGES_OVERRIDE = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "private_documents": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "public_media": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


def _add_cms_asset(institution, title, filename, content_type, payload, **fields):
    asset = CmsMediaAsset(
        institution=institution,
        title=title,
        file="",
        original_name=filename,
        content_type=content_type,
        size=len(payload),
        **fields,
    )
    asset.file.save(filename, ContentFile(payload), save=False)
    asset.save()
    return asset


@override_settings(STORAGES=STORAGES_OVERRIDE)
@pytest.mark.django_db
def test_cms_featured_media_requires_public_image_and_same_institution(api_client, base):
    from apps.institutions.models import Institution

    inst, admin, _ = base
    other = Institution.objects.create(code="OTHER5", name="Other Inst 5")
    api_client.force_authenticate(admin)
    document = _add_cms_asset(
        inst, "Notice", "notice.pdf", "application/pdf", b"pdf", is_public=True
    )
    private = _add_cms_asset(
        inst, "Secret", "secret.png", "image/png", b"png", is_public=False
    )
    foreign = _add_cms_asset(
        other, "Other", "other.png", "image/png", b"png", is_public=True
    )
    public = _add_cms_asset(
        inst, "Campus", "campus.png", "image/png", b"png", is_public=True, alt_text="Campus"
    )

    for bad in (document, private, foreign):
        r = api_client.post(
            "/api/v1/cms/pages/",
            {"slug": f"bad-{bad.id}", "title": "Bad", "featured_media": str(bad.id)},
            format="json",
        )
        assert r.status_code == 400
        assert "featured_media" in r.data["errors"]
        r_post = api_client.post(
            "/api/v1/cms/posts/",
            {"slug": f"bad-post-{bad.id}", "title": "Bad", "featured_media": str(bad.id)},
            format="json",
        )
        assert r_post.status_code == 400
        assert "featured_media" in r_post.data["errors"]

    page = api_client.post(
        "/api/v1/cms/pages/",
        {"slug": "good", "title": "Good", "featured_media": str(public.id)},
        format="json",
    )
    assert page.status_code == 201
    assert str(page.data["featured_media"]) == str(public.id)
    assert CmsPageRevision.objects.get(page_id=page.data["id"], version=1).snapshot[
        "featured_media_id"
    ] == str(public.id)

    post = api_client.post(
        "/api/v1/cms/posts/",
        {"slug": "good-post", "title": "Good post", "featured_media": str(public.id)},
        format="json",
    )
    assert post.status_code == 201
    assert str(post.data["featured_media"]) == str(public.id)
    assert CmsPostRevision.objects.get(post_id=post.data["id"], version=1).snapshot[
        "featured_media_id"
    ] == str(public.id)


@override_settings(
    STORAGES=STORAGES_OVERRIDE,
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
@pytest.mark.django_db
def test_public_cms_featured_media_exposes_approved_image_only(api_client, base):
    from apps.institutions.models import Institution

    inst, admin, _ = base
    other = Institution.objects.create(code="OTHER6", name="Other Inst 6")
    api_client.force_authenticate(admin)
    public = _add_cms_asset(
        inst, "Campus", "campus.png", "image/png", b"png", is_public=True, alt_text="Campus photo"
    )
    private = _add_cms_asset(
        inst, "Secret", "secret.jpg", "image/jpeg", b"jpg", is_public=False
    )
    foreign = _add_cms_asset(
        other, "Other", "other.png", "image/png", b"png", is_public=True
    )

    page = api_client.post(
        "/api/v1/cms/pages/",
        {"slug": "featured-page", "title": "Featured", "featured_media": str(public.id)},
        format="json",
    )
    assert page.status_code == 201
    assert api_client.post(f"/api/v1/cms/pages/{page.data['id']}/publish/").status_code == 200

    post = api_client.post(
        "/api/v1/cms/posts/",
        {"slug": "featured-post", "title": "Featured", "featured_media": str(public.id)},
        format="json",
    )
    assert post.status_code == 201
    assert api_client.post(f"/api/v1/cms/posts/{post.data['id']}/publish/").status_code == 200

    r_pages = api_client.get(f"/api/v1/cms/public/pages/?institution={inst.id}")
    assert r_pages.status_code == 200
    page_row = [row for row in r_pages.data if row["slug"] == "featured-page"][0]
    assert page_row["featured_media"] == {
        "id": str(public.id),
        "title": "Campus",
        "alt_text": "Campus photo",
        "content_type": "image/png",
        "src": f"/cms/public/media/{public.id}/content/",
    }

    r_posts = api_client.get(f"/api/v1/cms/public/posts/?institution={inst.id}")
    assert r_posts.status_code == 200
    post_row = [row for row in r_posts.data if row["slug"] == "featured-post"][0]
    assert post_row["featured_media"]["src"] == f"/cms/public/media/{public.id}/content/"

    CmsPage.objects.filter(id=page.data["id"]).update(featured_media=private)
    CmsPost.objects.filter(id=post.data["id"]).update(featured_media=foreign)
    r_pages = api_client.get(f"/api/v1/cms/public/pages/?institution={inst.id}")
    page_row = [row for row in r_pages.data if row["slug"] == "featured-page"][0]
    assert page_row["featured_media"] is None
    r_posts = api_client.get(f"/api/v1/cms/public/posts/?institution={inst.id}")
    post_row = [row for row in r_posts.data if row["slug"] == "featured-post"][0]
    assert post_row["featured_media"] is None


@pytest.mark.django_db
def test_cms_home_sections_are_scoped(api_client, base):
    from apps.institutions.models import Institution

    inst, admin, parent = base
    other = Institution.objects.create(code="OTHER2", name="Other Inst 2")
    CmsHomeSection.objects.create(
        institution=inst,
        title="Welcome",
        body="Body",
        order=1,
        is_public=True,
        is_active=True,
    )
    CmsHomeSection.objects.create(
        institution=other,
        title="Other",
        body="No",
        order=1,
        is_public=True,
        is_active=True,
    )

    api_client.force_authenticate(admin)
    created = api_client.post(
        "/api/v1/cms/home-sections/",
        {"title": "Admissions", "body": "Apply now", "order": 2, "is_public": True},
        format="json",
    )
    assert created.status_code == 201
    assert created.data["institution"] == inst.id
    r = api_client.get("/api/v1/cms/home-sections/")
    assert r.status_code == 200
    assert [row["title"] for row in r.data["results"]] == ["Welcome", "Admissions"]

    api_client.force_authenticate(parent)
    denied = api_client.post(
        "/api/v1/cms/home-sections/",
        {"title": "X", "body": "x"},
        format="json",
    )
    assert denied.status_code in {403, 404}


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
@pytest.mark.django_db
def test_public_cms_home_sections_only_public_active(api_client, base):
    inst, _, _ = base
    CmsHomeSection.objects.create(
        institution=inst,
        title="Public",
        body="Yes",
        link_label="Read more",
        link_url="/admissions",
        order=1,
        is_public=True,
        is_active=True,
    )
    CmsHomeSection.objects.create(
        institution=inst,
        title="Hidden",
        body="No",
        order=2,
        is_public=False,
        is_active=True,
    )
    CmsHomeSection.objects.create(
        institution=inst,
        title="Inactive",
        body="No",
        order=3,
        is_public=True,
        is_active=False,
    )
    r = api_client.get(f"/api/v1/cms/public/home-sections/?institution={inst.id}")
    assert r.status_code == 200
    assert [row["title"] for row in r.data] == ["Public"]
    assert r.data[0]["link_label"] == "Read more"
    assert "institution" not in r.data[0]


@pytest.mark.django_db
def test_cms_navigation_links_reject_unsafe_schemes(api_client, base):
    _, admin, _ = base
    api_client.force_authenticate(admin)
    bad_links = (
        "javascript:alert(1)",
        "data:text/html,<script>",
        "//evil.example",
        "/\\evil.example",
    )
    for bad in bad_links:
        r = api_client.post(
            "/api/v1/cms/menu-items/",
            {"label": "Bad", "url": bad, "order": 1},
            format="json",
        )
        assert r.status_code == 400
        assert "url" in r.data["errors"]
        h = api_client.post(
            "/api/v1/cms/home-sections/",
            {"title": "Bad", "body": "x", "link_label": "Bad", "link_url": bad, "order": 1},
            format="json",
        )
        assert h.status_code == 400
        assert "link_url" in h.data["errors"]

    r = api_client.post(
        "/api/v1/cms/menu-items/",
        {"label": "Events", "url": "/public/events", "order": 1},
        format="json",
    )
    assert r.status_code == 201
    assert r.data["url"] == "/public/events"

    h = api_client.post(
        "/api/v1/cms/home-sections/",
        {
            "title": "Site",
            "body": "x",
            "link_label": "Visit",
            "link_url": "https://example.org",
            "order": 1,
        },
        format="json",
    )
    assert h.status_code == 201
    assert h.data["link_url"] == "https://example.org"
