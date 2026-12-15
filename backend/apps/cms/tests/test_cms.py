import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cms.models import CmsPage, CmsPost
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
