import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal
from urllib.error import URLError

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.institutions.models import Campus, Institution
from apps.library.models import (
    Book,
    BookCopy,
    BookLoan,
    BookReservation,
    CatalogueImportBatch,
    DigitalResource,
    LibraryCategory,
    LibraryFine,
    LibraryMember,
    LibraryNotificationEvent,
)
from apps.notifications.models import Notification, NotificationTemplate
from apps.permissions.models import Role, UserRole
from apps.permissions.roles import INSTITUTION_ADMIN, PARENT_GUARDIAN


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def base(db):
    inst = Institution.objects.create(code="LIB", name="Library Inst")
    campus = Campus.objects.create(institution=inst, code="MAIN", name="Main")
    User = get_user_model()
    admin = User.objects.create_user(
        email="lib-admin@test.com", password="pass12345", institution=inst, campus=campus
    )
    parent = User.objects.create_user(
        email="lib-parent@test.com", password="pass12345", institution=inst, campus=campus
    )
    borrower = User.objects.create_user(
        email="lib-borrower@test.com", password="pass12345", institution=inst, campus=campus
    )
    for role_name in (INSTITUTION_ADMIN, PARENT_GUARDIAN):
        Role.objects.get_or_create(name=role_name, defaults={"is_system": True})
    UserRole.objects.create(user=admin, role=Role.objects.get(name=INSTITUTION_ADMIN))
    UserRole.objects.create(user=parent, role=Role.objects.get(name=PARENT_GUARDIAN))
    category = LibraryCategory.objects.create(institution=inst, code="FIC", name="Fiction")
    member = LibraryMember.objects.create(
        institution=inst,
        campus=campus,
        user=borrower,
        member_code="MEM-001",
        member_type=LibraryMember.MemberType.STUDENT,
    )
    return {
        "inst": inst,
        "campus": campus,
        "admin": admin,
        "parent": parent,
        "borrower": borrower,
        "category": category,
        "member": member,
    }


def make_book(base, title):
    return Book.objects.create(
        institution=base["inst"],
        category=base["category"],
        title=title,
        author="Test Author",
        isbn=f"ISBN-{title}",
    )


def make_copy(base, book, barcode):
    return BookCopy.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        book=book,
        barcode=barcode,
        status=BookCopy.Status.AVAILABLE,
    )


def loan_payload(copy, member, due_at=None):
    payload = {"copy": str(copy.id), "member": str(member.id), "notes": "API issue"}
    if due_at:
        payload["due_at"] = due_at.isoformat()
    return payload


class FakeProviderResponse:
    def __init__(self, status=202):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


@pytest.mark.django_db
def test_admin_can_create_library_records(api_client, base):
    api_client.force_authenticate(base["admin"])
    response = api_client.post(
        "/api/v1/library/books/",
        {
            "category": str(base["category"].id),
            "title": "API Book",
            "author": "API Author",
        },
        format="json",
    )
    assert response.status_code == 201
    assert Book.objects.filter(title="API Book").exists()


@pytest.mark.django_db
def test_issue_book_creates_loan_and_updates_copy(api_client, base):
    book = make_book(base, "ISSUE-BOOK")
    copy = make_copy(base, book, "COPY-ISSUE")
    due_at = timezone.now() + timedelta(days=7)
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy, base["member"], due_at),
        format="json",
    )
    assert response.status_code == 201
    loan = BookLoan.objects.get(copy=copy)
    assert loan.status == BookLoan.Status.ACTIVE
    assert loan.issued_by_id == base["admin"].id
    copy.refresh_from_db()
    assert copy.status == BookCopy.Status.ISSUED


@pytest.mark.django_db
def test_on_time_return_has_no_fine_and_restores_copy(api_client, base):
    book = make_book(base, "RETURN-BOOK")
    copy = make_copy(base, book, "COPY-RETURN")
    due_at = timezone.now() + timedelta(days=7)
    api_client.force_authenticate(base["admin"])
    loan_response = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy, base["member"], due_at),
        format="json",
    )
    loan = BookLoan.objects.get(pk=loan_response.data["id"])

    response = api_client.post(
        f"/api/v1/library/loans/{loan.id}/return_book/",
        {"notes": "Returned on time"},
        format="json",
    )
    assert response.status_code == 200
    assert response.data["fine"] is None
    loan.refresh_from_db()
    copy.refresh_from_db()
    assert loan.status == BookLoan.Status.RETURNED
    assert copy.status == BookCopy.Status.AVAILABLE
    assert LibraryFine.objects.count() == 0


@pytest.mark.django_db
def test_overdue_return_creates_fine_that_can_be_paid(api_client, base):
    book = make_book(base, "OVERDUE-BOOK")
    copy = make_copy(base, book, "COPY-OVERDUE")
    copy.status = BookCopy.Status.ISSUED
    copy.save(update_fields=["status"])
    loan = BookLoan.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        copy=copy,
        member=base["member"],
        issued_by=base["admin"],
        due_at=timezone.now() - timedelta(days=3),
        created_by=base["admin"],
        updated_by=base["admin"],
    )
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        f"/api/v1/library/loans/{loan.id}/return_book/",
        {"fine_per_day": "2.00", "notes": "Returned late"},
        format="json",
    )
    assert response.status_code == 200
    fine = LibraryFine.objects.get(loan=loan)
    assert fine.amount >= Decimal("6.00")
    assert fine.status == LibraryFine.Status.OUTSTANDING

    paid = api_client.post(
        f"/api/v1/library/fines/{fine.id}/pay/", {}, format="json"
    )
    assert paid.status_code == 200
    fine.refresh_from_db()
    assert fine.status == LibraryFine.Status.PAID
    assert fine.paid_at is not None


@pytest.mark.django_db
def test_loan_renewal_extends_due_date(api_client, base):
    book = make_book(base, "RENEW-BOOK")
    copy = make_copy(base, book, "COPY-RENEW")
    due_at = timezone.now() + timedelta(days=2)
    api_client.force_authenticate(base["admin"])
    loan_response = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy, base["member"], due_at),
        format="json",
    )
    loan = BookLoan.objects.get(pk=loan_response.data["id"])

    response = api_client.post(
        f"/api/v1/library/loans/{loan.id}/renew/", {"days": 5}, format="json"
    )
    assert response.status_code == 200
    loan.refresh_from_db()
    assert loan.renewal_count == 1
    assert loan.due_at > due_at


@pytest.mark.django_db
def test_reservation_duplicate_is_denied_and_cancel_works(api_client, base):
    book = make_book(base, "RESERVE-BOOK")
    api_client.force_authenticate(base["admin"])
    payload = {"book": str(book.id), "member": str(base["member"].id)}
    first = api_client.post("/api/v1/library/reservations/", payload, format="json")
    assert first.status_code == 201
    duplicate = api_client.post("/api/v1/library/reservations/", payload, format="json")
    assert duplicate.status_code == 400

    reservation = BookReservation.objects.get(book=book, member=base["member"])
    cancelled = api_client.post(
        f"/api/v1/library/reservations/{reservation.id}/cancel/",
        {"notes": "No longer needed"},
        format="json",
    )
    assert cancelled.status_code == 200
    reservation.refresh_from_db()
    assert reservation.status == BookReservation.Status.CANCELLED


@pytest.mark.django_db
def test_borrowing_limit_and_parent_access_are_enforced(api_client, base):
    book_one = make_book(base, "LIMIT-ONE")
    book_two = make_book(base, "LIMIT-TWO")
    copy_one = make_copy(base, book_one, "COPY-LIMIT-1")
    copy_two = make_copy(base, book_two, "COPY-LIMIT-2")
    base["member"].max_books = 1
    base["member"].save(update_fields=["max_books"])
    due_at = timezone.now() + timedelta(days=7)
    api_client.force_authenticate(base["admin"])
    first = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy_one, base["member"], due_at),
        format="json",
    )
    second = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy_two, base["member"], due_at),
        format="json",
    )
    assert first.status_code == 201
    assert second.status_code == 400

    api_client.force_authenticate(base["parent"])
    denied = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy_two, base["member"], due_at),
        format="json",
    )
    assert denied.status_code in {403, 404}


@pytest.mark.django_db
def test_catalogue_import_creates_books_copies_and_reports_row_errors(api_client, base):
    api_client.force_authenticate(base["admin"])
    rows = [
        {
            "title": "IMPORTED-BOOK",
            "author": "Import Author",
            "isbn": "ISBN-IMPORT-1",
            "category_code": "FIC",
            "copy_barcodes": ["IMPORT-COPY-1", "IMPORT-COPY-2"],
            "shelf_location": "A1",
        },
        {
            "title": "IMPORTED-DUPLICATE",
            "copy_barcodes": ["IMPORT-COPY-1"],
        },
    ]
    response = api_client.post(
        "/api/v1/library/catalogue-imports/",
        {"source": "vendor-feed", "rows": rows},
        format="json",
    )
    assert response.status_code == 201
    batch = CatalogueImportBatch.objects.get(pk=response.data["id"])
    assert batch.status == CatalogueImportBatch.Status.PARTIAL
    assert batch.imported_books == 1
    assert batch.imported_copies == 2
    assert batch.failed_rows == 1
    assert batch.error_log[0]["row"] == 2
    assert BookCopy.objects.filter(book__title="IMPORTED-BOOK").count() == 2


@pytest.mark.django_db
def test_opac_search_returns_available_copy_counts(api_client, base):
    book = make_book(base, "OPAC-SEARCH")
    make_copy(base, book, "COPY-OPAC-1")
    issued_copy = make_copy(base, book, "COPY-OPAC-2")
    issued_copy.status = BookCopy.Status.ISSUED
    issued_copy.save(update_fields=["status"])
    api_client.force_authenticate(base["admin"])

    response = api_client.get("/api/v1/library/books/opac/", {"q": "OPAC-SEARCH"})
    assert response.status_code == 200
    result = next(item for item in response.data if item["title"] == "OPAC-SEARCH")
    assert result["available_copies"] == 1


@pytest.mark.django_db
def test_copy_barcode_label_available_to_admin_and_denied_to_parent(api_client, base):
    book = make_book(base, "BARCODE-BOOK")
    copy = make_copy(base, book, "COPY-BARCODE-1")
    api_client.force_authenticate(base["admin"])

    response = api_client.get(f"/api/v1/library/book-copies/{copy.id}/barcode/")
    assert response.status_code == 200
    assert response.data["barcode"] == "COPY-BARCODE-1"
    assert "<svg" in response.data["barcode_svg"]
    assert "COPY-BARCODE-1" in response.data["barcode_svg"]

    api_client.force_authenticate(base["parent"])
    denied = api_client.get(f"/api/v1/library/book-copies/{copy.id}/barcode/")
    assert denied.status_code in {403, 404}


@pytest.mark.django_db
def test_issue_book_creates_in_app_notification(api_client, base):
    book = make_book(base, "NOTIFY-BOOK")
    copy = make_copy(base, book, "COPY-NOTIFY-1")
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy, base["member"]),
        format="json",
    )
    assert response.status_code == 201
    notification = Notification.objects.get(
        recipient_user=base["borrower"], template_code="library.book_issued"
    )
    assert notification.institution_id == base["inst"].id
    assert notification.status == Notification.Status.SENT
    assert notification.payload["loan_id"] == response.data["id"]


@override_settings(LIBRARY_NOTIFICATION_DELIVERY_ENABLED=False)
@pytest.mark.django_db
def test_library_notification_delivery_disabled_by_default(api_client, base, monkeypatch):
    def unexpected_urlopen(request, timeout):
        raise AssertionError("disabled notification delivery must not call the provider")

    monkeypatch.setattr(
        "apps.library.notification_delivery.urlopen", unexpected_urlopen
    )
    book = make_book(base, "NO-DELIVERY-BOOK")
    copy = make_copy(base, book, "COPY-NO-DELIVERY-1")
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy, base["member"]),
        format="json",
    )
    assert response.status_code == 201
    notification = Notification.objects.get(
        recipient_user=base["borrower"], template_code="library.book_issued"
    )
    assert notification.provider == "in_app"
    assert notification.provider_ref == ""
    assert notification.error_message == ""


@override_settings(
    LIBRARY_NOTIFICATION_DELIVERY_ENABLED=True,
    LIBRARY_NOTIFICATION_DELIVERY_URL="https://provider.example/library/notifications",
    LIBRARY_NOTIFICATION_DELIVERY_TOKEN="library-token",
    LIBRARY_NOTIFICATION_DELIVERY_TIMEOUT_SECONDS=7,
    LIBRARY_NOTIFICATION_DELIVERY_PROVIDER="library-mock",
)
@pytest.mark.django_db
def test_library_notification_delivery_sends_metadata_and_records_success(
    api_client, base, monkeypatch
):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["method"] = request.get_method()
        captured["headers"] = {
            key.lower(): value for key, value in request.header_items()
        }
        captured["body"] = request.data
        return FakeProviderResponse(202)

    monkeypatch.setattr("apps.library.notification_delivery.urlopen", fake_urlopen)
    book = make_book(base, "DELIVERY-BOOK")
    copy = make_copy(base, book, "COPY-DELIVERY-1")
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy, base["member"]),
        format="json",
    )
    assert response.status_code == 201
    notification = Notification.objects.get(
        recipient_user=base["borrower"], template_code="library.book_issued"
    )
    payload = json.loads(captured["body"])
    assert captured["url"] == "https://provider.example/library/notifications"
    assert captured["method"] == "POST"
    assert captured["timeout"] == 7
    assert captured["headers"]["authorization"] == "Bearer library-token"
    assert captured["headers"]["idempotency-key"] == str(notification.pk)
    assert payload["event"] == "library.notification.delivery"
    assert payload["notification_id"] == str(notification.pk)
    assert payload["institution_id"] == str(base["inst"].id)
    assert payload["campus_id"] == str(base["campus"].id)
    assert payload["template_code"] == "library.book_issued"
    assert "recipient" not in payload
    assert "body" not in payload
    assert notification.provider == "library-mock"
    assert notification.provider_ref == str(notification.pk)
    assert notification.status == Notification.Status.SENT
    assert notification.error_message == ""


@override_settings(
    LIBRARY_NOTIFICATION_DELIVERY_ENABLED=True,
    LIBRARY_NOTIFICATION_DELIVERY_URL="https://provider.example/library/notifications",
    LIBRARY_NOTIFICATION_DELIVERY_PROVIDER="library-mock",
)
@pytest.mark.django_db
def test_library_notification_delivery_failure_does_not_roll_back_issue(
    api_client, base, monkeypatch
):
    def failing_urlopen(request, timeout):
        raise URLError("provider offline")

    monkeypatch.setattr("apps.library.notification_delivery.urlopen", failing_urlopen)
    book = make_book(base, "FAILING-DELIVERY-BOOK")
    copy = make_copy(base, book, "COPY-FAILING-DELIVERY-1")
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy, base["member"]),
        format="json",
    )
    assert response.status_code == 201
    assert BookLoan.objects.filter(pk=response.data["id"]).exists()
    notification = Notification.objects.get(
        recipient_user=base["borrower"], template_code="library.book_issued"
    )
    assert notification.status == Notification.Status.FAILED
    assert notification.provider == "library-mock"
    assert "provider offline" in notification.error_message


@override_settings(
    LIBRARY_NOTIFICATION_DELIVERY_ENABLED=True,
    LIBRARY_NOTIFICATION_DELIVERY_URL="http://127.0.0.1:8000/library/notifications",
)
@pytest.mark.django_db
def test_library_notification_delivery_rejects_unsafe_url(
    api_client, base, monkeypatch
):
    def unexpected_urlopen(request, timeout):
        raise AssertionError("unsafe notification URL must not be called")

    monkeypatch.setattr(
        "apps.library.notification_delivery.urlopen", unexpected_urlopen
    )
    book = make_book(base, "UNSAFE-DELIVERY-BOOK")
    copy = make_copy(base, book, "COPY-UNSAFE-DELIVERY-1")
    api_client.force_authenticate(base["admin"])

    response = api_client.post(
        "/api/v1/library/loans/",
        loan_payload(copy, base["member"]),
        format="json",
    )
    assert response.status_code == 201
    notification = Notification.objects.get(
        recipient_user=base["borrower"], template_code="library.book_issued"
    )
    assert notification.status == Notification.Status.FAILED
    assert notification.error_message == "notification_delivery_url_unsafe"


def catalogue_csv_upload(content, name="catalogue.csv"):
    return SimpleUploadedFile(name, content.encode("utf-8"), content_type="text/csv")


@pytest.mark.django_db
def test_catalogue_file_upload_creates_books_copies_and_reports_row_errors(api_client, base):
    api_client.force_authenticate(base["admin"])
    content = (
        "title,author,isbn,category_code,copy_barcodes,shelf_location\n"
        "CSV-BOOK,CSV Author,ISBN-CSV-1,FIC,CSV-COPY-1;CSV-COPY-2,A1\n"
        "CSV-DUPLICATE,Duplicate Author,ISBN-CSV-2,FIC,CSV-COPY-1,B1\n"
    )
    response = api_client.post(
        "/api/v1/library/catalogue-imports/upload/",
        {"file": catalogue_csv_upload(content)},
        format="multipart",
    )
    assert response.status_code == 201
    batch = CatalogueImportBatch.objects.get(pk=response.data["id"])
    assert batch.source == "catalogue.csv"
    assert batch.status == CatalogueImportBatch.Status.PARTIAL
    assert batch.imported_books == 1
    assert batch.imported_copies == 2
    assert batch.failed_rows == 1
    assert batch.error_log[0]["row"] == 2
    assert BookCopy.objects.filter(book__title="CSV-BOOK").count() == 2


@pytest.mark.django_db
def test_catalogue_file_upload_rejects_invalid_header(api_client, base):
    api_client.force_authenticate(base["admin"])
    response = api_client.post(
        "/api/v1/library/catalogue-imports/upload/",
        {"file": catalogue_csv_upload("author,isbn\nCSV Author,ISBN-BAD\n", "bad.csv")},
        format="multipart",
    )
    assert response.status_code == 400
    assert CatalogueImportBatch.objects.count() == 0


@pytest.mark.django_db
def test_parent_cannot_upload_catalogue_file(api_client, base):
    api_client.force_authenticate(base["parent"])
    response = api_client.post(
        "/api/v1/library/catalogue-imports/upload/",
        {
            "file": catalogue_csv_upload(
                "title,barcode\nNO-ACCESS-BOOK,NO-ACCESS-COPY\n"
            )
        },
        format="multipart",
    )
    assert response.status_code in {403, 404}
    assert CatalogueImportBatch.objects.count() == 0
    assert Book.objects.filter(title="NO-ACCESS-BOOK").count() == 0


def marc_marcxml_upload(content, name="catalogue.xml"):
    return SimpleUploadedFile(name, content.encode("utf-8"), content_type="application/xml")


@pytest.mark.django_db
def test_marcxml_upload_creates_books_and_copies(api_client, base):
    api_client.force_authenticate(base["admin"])
    language = " " * 35 + "eng"
    content = (
        '<collection xmlns="http://www.loc.gov/MARC21/slim">'
        '<record><controlfield tag="008">'
        + language
        + '</controlfield><datafield tag="020" ind1=" " ind2=" ">'
        '<subfield code="a">978-1-111</subfield></datafield>'
        '<datafield tag="245" ind1="1" ind2="0">'
        '<subfield code="a">MARC Book One</subfield>'
        '<subfield code="b">a story</subfield>'
        '<subfield code="c">Ada Writer</subfield></datafield>'
        '<datafield tag="260" ind1=" " ind2=" ">'
        '<subfield code="b">MARC Press</subfield>'
        '<subfield code="c">2026</subfield></datafield>'
        '<datafield tag="650" ind1=" " ind2="0">'
        '<subfield code="a">Cataloguing</subfield></datafield>'
        '<datafield tag="999" ind1=" " ind2=" ">'
        '<subfield code="a">MARC-COPY-1</subfield></datafield></record>'
        '<record><datafield tag="245" ind1="1" ind2="0">'
        '<subfield code="a">MARC Book Two</subfield></datafield>'
        '<datafield tag="100" ind1="1" ind2=" ">'
        '<subfield code="a">Bea Writer</subfield></datafield>'
        '<datafield tag="999" ind1=" " ind2=" ">'
        '<subfield code="a">MARC-COPY-2</subfield></datafield></record>'
        "</collection>"
    )
    response = api_client.post(
        "/api/v1/library/catalogue-imports/marc/",
        {"file": marc_marcxml_upload(content)},
        format="multipart",
    )
    assert response.status_code == 201
    batch = CatalogueImportBatch.objects.get(pk=response.data["id"])
    assert batch.imported_books == 2
    assert batch.imported_copies == 2
    book = Book.objects.get(title="MARC Book One a story")
    assert book.author == "Ada Writer"
    assert book.publisher == "MARC Press 2026"
    assert book.subject == "Cataloguing"
    assert book.language == "eng"
    assert BookCopy.objects.filter(book=book, barcode="MARC-COPY-1").exists()


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
@pytest.mark.django_db
def test_public_opac_requires_institution_and_returns_allowlisted_fields(api_client, base):
    active = make_book(base, "PUBLIC-ACTIVE")
    inactive = make_book(base, "PUBLIC-INACTIVE")
    inactive.is_active = False
    inactive.save(update_fields=["is_active"])
    make_copy(base, active, "PUBLIC-COPY-1")
    make_copy(base, inactive, "PUBLIC-COPY-2")

    missing = api_client.get("/api/v1/library/public/opac/")
    assert missing.status_code == 400

    response = api_client.get(
        f"/api/v1/library/public/opac/?institution={base['inst'].id}"
    )
    assert response.status_code == 200
    assert len(response.data) == 1
    record = response.data[0]
    assert record["title"] == "PUBLIC-ACTIVE"
    assert record["available_copies"] == 1
    assert "institution" not in record
    assert "created_by" not in record
    assert "updated_by" not in record


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
@pytest.mark.django_db
def test_digital_resources_are_scoped_and_public_metadata_is_allowlisted(api_client, base):
    api_client.force_authenticate(base["admin"])
    created = api_client.post(
        "/api/v1/library/digital-resources/",
        {
            "title": "Public Research Database",
            "description": "Open access index",
            "resource_type": "database",
            "access_level": "public",
            "external_url": "https://library.example.org/research",
        },
        format="json",
    )
    assert created.status_code == 201
    resource = DigitalResource.objects.get(pk=created.data["id"])
    assert resource.institution_id == base["inst"].id
    assert resource.campus_id == base["campus"].id

    invalid = api_client.post(
        "/api/v1/library/digital-resources/",
        {
            "title": "Unsafe Link",
            "resource_type": "other",
            "external_url": "http://localhost/resource",
        },
        format="json",
    )
    assert invalid.status_code == 400

    public_client = APIClient()
    public = public_client.get(
        f"/api/v1/library/public/digital-resources/?institution={base['inst'].id}"
    )
    assert public.status_code == 200
    assert len(public.data) == 1
    assert public.data[0]["title"] == "Public Research Database"
    assert "created_by" not in public.data[0]
    assert "file" not in public.data[0]

    download = public_client.get(
        f"/api/v1/library/digital-resources/{resource.id}/download/"
    )
    assert download.status_code in {401, 403}


@override_settings(
    LIBRARY_NOTIFICATION_WEBHOOK_SECRETS={"mock": "library-secret"},
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
@pytest.mark.django_db
def test_library_notification_webhook_is_signed_and_idempotent(api_client, base):
    notification = Notification.objects.create(
        institution=base["inst"],
        campus=base["campus"],
        recipient_email="borrower@example.com",
        channel=NotificationTemplate.Channel.EMAIL,
        template_code="library.overdue",
        subject="Overdue book",
        body="Please return the book.",
    )
    payload = {
        "provider": "mock",
        "event_id": "evt-library-1",
        "notification": str(notification.id),
        "status": "read",
        "detail": "Recipient opened the message.",
    }
    body = json.dumps(payload, separators=(",", ":"))
    signature = hmac.new(
        b"library-secret", body.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    response = api_client.post(
        "/api/v1/library/notification-webhook/receive/",
        data=body,
        content_type="application/json",
        HTTP_X_LIBRARY_SIGNATURE=signature,
    )
    assert response.status_code == 200
    event = LibraryNotificationEvent.objects.get(
        provider="mock", event_id="evt-library-1"
    )
    assert event.notification_id == notification.id
    notification.refresh_from_db()
    assert notification.status == Notification.Status.READ
    assert notification.provider == "mock"
    assert notification.provider_ref == "evt-library-1"

    repeated = api_client.post(
        "/api/v1/library/notification-webhook/receive/",
        data=body,
        content_type="application/json",
        HTTP_X_LIBRARY_SIGNATURE=signature,
    )
    assert repeated.status_code == 200
    assert LibraryNotificationEvent.objects.count() == 1

    rejected = api_client.post(
        "/api/v1/library/notification-webhook/receive/",
        data=body,
        content_type="application/json",
        HTTP_X_LIBRARY_SIGNATURE="bad-signature",
    )
    assert rejected.status_code == 400
    assert LibraryNotificationEvent.objects.count() == 1
