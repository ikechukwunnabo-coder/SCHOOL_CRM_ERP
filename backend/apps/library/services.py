import csv
import hashlib
import hmac
import io
import math
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import urlparse

from defusedxml import ElementTree as ET
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import log_event
from apps.notifications.models import Notification, NotificationTemplate
from apps.notifications.services import create_notification

from .models import (
    Book,
    BookCopy,
    BookLoan,
    BookReservation,
    CatalogueImportBatch,
    LibraryCategory,
    LibraryFine,
    LibraryNotificationEvent,
)
from .notification_delivery import deliver_library_notification

DEFAULT_LOAN_DAYS = 14
DEFAULT_FINE_PER_DAY = Decimal("10.00")
MAX_RENEWALS = 2


def _deliver_notification(notification):
    result = deliver_library_notification(notification=notification)
    if result is None:
        return None

    provider = str(result.get("provider") or "").strip() or notification.provider
    update_fields = []
    if notification.provider != provider:
        notification.provider = provider
        update_fields.append("provider")

    if result.get("delivered"):
        if notification.status != Notification.Status.SENT:
            notification.status = Notification.Status.SENT
            update_fields.append("status")
        if notification.sent_at is None:
            notification.sent_at = timezone.now()
            update_fields.append("sent_at")
        if notification.error_message:
            notification.error_message = ""
            update_fields.append("error_message")
        if provider and not notification.provider_ref:
            notification.provider_ref = str(notification.pk)
            update_fields.append("provider_ref")
        event_name = "library.notification.delivery_succeeded"
    else:
        error = str(result.get("error") or "Provider delivery failed.")[:1000]
        if notification.status != Notification.Status.FAILED:
            notification.status = Notification.Status.FAILED
            update_fields.append("status")
        if notification.error_message != error:
            notification.error_message = error
            update_fields.append("error_message")
        event_name = "library.notification.delivery_failed"

    if update_fields:
        update_fields.append("updated_at")
        notification.save(update_fields=update_fields)

    log_event(
        event_name,
        actor=None,
        target_type="notifications.Notification",
        target_id=notification.pk,
        institution_id=notification.institution_id,
        campus_id=notification.campus_id,
        metadata={
            "channel": notification.channel,
            "template": notification.template_code,
            "provider": provider,
        },
    )
    return notification


def _notify_member(*, event, member, actor, subject, body, payload):
    if not member.user_id:
        return None
    notification = create_notification(
        actor=actor,
        institution_id=member.institution_id,
        campus_id=member.campus_id,
        recipient_user=member.user,
        channel=NotificationTemplate.Channel.IN_APP,
        template_code=f"library.{event}",
        subject=subject,
        body=body,
        payload=payload,
    )
    _deliver_notification(notification)
    return notification


def issue_book(*, copy, member, due_at=None, actor=None, notes=""):
    if copy.institution_id != member.institution_id:
        raise ValidationError({"copy": "Copy and member must belong to the same institution."})
    if not member.is_active:
        raise ValidationError({"member": "This library member is inactive."})
    if not copy.book.is_active:
        raise ValidationError({"copy": "This book is inactive."})
    resolved_due_at = due_at or timezone.now() + timedelta(days=DEFAULT_LOAN_DAYS)
    if resolved_due_at <= timezone.now():
        raise ValidationError({"due_at": "Due date must be in the future."})

    with transaction.atomic():
        locked_copy = BookCopy.objects.select_for_update().get(pk=copy.pk)
        if locked_copy.status != BookCopy.Status.AVAILABLE:
            raise ValidationError({"copy": "This copy is not available for issue."})
        active_count = BookLoan.objects.filter(
            member=member,
            status__in=[BookLoan.Status.ACTIVE, BookLoan.Status.OVERDUE],
        ).count()
        if active_count >= member.max_books:
            raise ValidationError({"member": "The member has reached the borrowing limit."})
        loan = BookLoan.objects.create(
            institution_id=member.institution_id,
            campus_id=locked_copy.campus_id or member.campus_id,
            copy=locked_copy,
            member=member,
            issued_by=actor,
            due_at=resolved_due_at,
            notes=notes,
            created_by=actor,
            updated_by=actor,
        )
        BookCopy.objects.filter(pk=locked_copy.pk).update(
            status=BookCopy.Status.ISSUED,
            updated_by=actor,
            updated_at=timezone.now(),
        )
        locked_copy.status = BookCopy.Status.ISSUED
    _notify_member(
        event="book_issued",
        member=member,
        actor=actor,
        subject="Library book issued",
        body=f"{locked_copy.book.title} is due on {resolved_due_at:%Y-%m-%d}.",
        payload={"loan_id": str(loan.pk), "copy_barcode": locked_copy.barcode},
    )
    return loan


def return_book(*, loan, actor=None, fine_per_day=None, notes=""):
    if loan.status not in {BookLoan.Status.ACTIVE, BookLoan.Status.OVERDUE}:
        raise ValidationError({"loan": "Only active loans can be returned."})
    rate = DEFAULT_FINE_PER_DAY if fine_per_day is None else Decimal(str(fine_per_day))
    if rate < 0:
        raise ValidationError({"fine_per_day": "Fine rate cannot be negative."})

    with transaction.atomic():
        locked_loan = BookLoan.objects.select_for_update().get(pk=loan.pk)
        returned_at = timezone.now()
        overdue_days = 0
        if returned_at > locked_loan.due_at:
            seconds = (returned_at - locked_loan.due_at).total_seconds()
            overdue_days = max(1, math.ceil(seconds / 86400))
        fine = None
        if overdue_days:
            fine = LibraryFine.objects.create(
                institution_id=locked_loan.institution_id,
                campus_id=locked_loan.campus_id,
                loan=locked_loan,
                member=locked_loan.member,
                amount=rate * overdue_days,
                reason=f"Overdue by {overdue_days} day(s)",
                notes=notes,
                created_by=actor,
                updated_by=actor,
            )
        BookLoan.objects.filter(pk=locked_loan.pk).update(
            status=BookLoan.Status.RETURNED,
            returned_at=returned_at,
            notes=notes or locked_loan.notes,
            updated_by=actor,
            updated_at=returned_at,
        )
        BookCopy.objects.filter(pk=locked_loan.copy_id).update(
            status=BookCopy.Status.AVAILABLE,
            updated_by=actor,
            updated_at=returned_at,
        )
        locked_loan.status = BookLoan.Status.RETURNED
        locked_loan.returned_at = returned_at
    body = f"{locked_loan.copy.book.title} was returned."
    if fine is not None:
        body += f" An overdue fine of {fine.amount} was assessed."
    _notify_member(
        event="book_returned",
        member=locked_loan.member,
        actor=actor,
        subject="Library book returned",
        body=body,
        payload={"loan_id": str(locked_loan.pk), "fine_id": str(fine.pk) if fine else None},
    )
    return locked_loan, fine


def renew_loan(*, loan, days, actor=None, notes=""):
    days = int(days)
    if days <= 0:
        raise ValidationError({"days": "Renewal days must be positive."})
    with transaction.atomic():
        locked_loan = BookLoan.objects.select_for_update().get(pk=loan.pk)
        if locked_loan.status not in {BookLoan.Status.ACTIVE, BookLoan.Status.OVERDUE}:
            raise ValidationError({"loan": "Only active loans can be renewed."})
        if locked_loan.renewal_count >= MAX_RENEWALS:
            raise ValidationError({"loan": "This loan has reached the renewal limit."})
        due_at = locked_loan.due_at + timedelta(days=days)
        BookLoan.objects.filter(pk=locked_loan.pk).update(
            status=BookLoan.Status.ACTIVE,
            due_at=due_at,
            renewal_count=locked_loan.renewal_count + 1,
            notes=notes or locked_loan.notes,
            updated_by=actor,
            updated_at=timezone.now(),
        )
        locked_loan.status = BookLoan.Status.ACTIVE
        locked_loan.due_at = due_at
        locked_loan.renewal_count += 1
    return locked_loan


def reserve_book(*, book, member, actor=None, expires_at=None, notes=""):
    if book.institution_id != member.institution_id:
        raise ValidationError({"book": "Book and member must belong to the same institution."})
    if not book.is_active:
        raise ValidationError({"book": "This book is inactive."})
    if not member.is_active:
        raise ValidationError({"member": "This library member is inactive."})
    active = BookReservation.objects.filter(
        book=book,
        member=member,
        status=BookReservation.Status.ACTIVE,
    ).exists()
    if active:
        raise ValidationError({"book": "The member already has an active reservation."})
    reservation = BookReservation.objects.create(
        institution_id=member.institution_id,
        campus_id=member.campus_id,
        book=book,
        member=member,
        expires_at=expires_at,
        notes=notes,
        created_by=actor,
        updated_by=actor,
    )
    _notify_member(
        event="book_reserved",
        member=member,
        actor=actor,
        subject="Library reservation",
        body=f"Your reservation for {book.title} is active.",
        payload={"reservation_id": str(reservation.pk), "book_id": str(book.pk)},
    )
    return reservation


def cancel_reservation(*, reservation, actor=None, notes=""):
    if reservation.status != BookReservation.Status.ACTIVE:
        raise ValidationError({"reservation": "Only active reservations can be cancelled."})
    now = timezone.now()
    BookReservation.objects.filter(pk=reservation.pk).update(
        status=BookReservation.Status.CANCELLED,
        notes=notes or reservation.notes,
        updated_by=actor,
        updated_at=now,
    )
    reservation.status = BookReservation.Status.CANCELLED
    return reservation


def settle_fine(*, fine, action, actor=None, notes=""):
    if fine.status != LibraryFine.Status.OUTSTANDING:
        raise ValidationError({"fine": "Only outstanding fines can be settled."})
    if action not in {LibraryFine.Status.PAID, LibraryFine.Status.WAIVED}:
        raise ValidationError({"action": "Unsupported fine settlement action."})
    now = timezone.now()
    LibraryFine.objects.filter(pk=fine.pk).update(
        status=action,
        paid_at=now if action == LibraryFine.Status.PAID else None,
        notes=notes or fine.notes,
        updated_by=actor,
        updated_at=now,
    )
    fine.status = action
    fine.paid_at = now if action == LibraryFine.Status.PAID else None
    return fine


def import_catalogue(*, rows, source, institution, campus=None, actor=None):
    if not isinstance(rows, list) or not rows:
        raise ValidationError({"rows": "At least one catalogue row is required."})
    source = str(source or "").strip()
    if not source:
        raise ValidationError({"source": "A source is required."})
    if campus is not None and campus.institution_id != institution.id:
        raise ValidationError({"campus": "Campus is outside the institution."})

    batch = CatalogueImportBatch.objects.create(
        institution=institution,
        source=source,
        rows=rows,
        total_rows=len(rows),
        created_by=actor,
        updated_by=actor,
        completed_at=timezone.now(),
    )
    imported_book_ids = set()
    imported_copies = 0
    failed_rows = 0
    errors = []
    seen_barcodes = set()

    for index, row in enumerate(rows, start=1):
        try:
            with transaction.atomic():
                if not isinstance(row, dict):
                    raise ValueError("Each catalogue row must be an object.")
                title = str(row.get("title") or "").strip()
                if not title:
                    raise ValueError("title is required.")
                author = str(row.get("author") or "").strip()
                isbn = str(row.get("isbn") or "").strip()
                category_code = str(row.get("category_code") or "").strip()
                category = None
                if category_code:
                    category = LibraryCategory.objects.filter(
                        institution=institution, code=category_code
                    ).first()
                    if category is None:
                        raise ValueError(f"Unknown category_code: {category_code}")

                book = None
                if isbn:
                    book = Book.objects.filter(institution=institution, isbn=isbn).first()
                if book is None:
                    book = Book.objects.filter(
                        institution=institution, title=title, author=author
                    ).first()
                if book is None:
                    book = Book.objects.create(
                        institution=institution,
                        category=category,
                        title=title,
                        author=author,
                        isbn=isbn,
                        publisher=str(row.get("publisher") or "").strip(),
                        subject=str(row.get("subject") or "").strip(),
                        edition=str(row.get("edition") or "").strip(),
                        language=str(row.get("language") or "").strip(),
                        description=str(row.get("description") or "").strip(),
                        created_by=actor,
                        updated_by=actor,
                    )

                raw_barcodes = row.get("copy_barcodes")
                if raw_barcodes is None and row.get("barcode"):
                    raw_barcodes = [row["barcode"]]
                if raw_barcodes is None:
                    raw_barcodes = []
                if not isinstance(raw_barcodes, list):
                    raise ValueError("copy_barcodes must be a list.")

                acquisition_date = None
                if row.get("acquisition_date"):
                    acquisition_date = date.fromisoformat(str(row["acquisition_date"]))
                acquisition_cost = None
                if row.get("acquisition_cost") not in (None, ""):
                    acquisition_cost = Decimal(str(row["acquisition_cost"]))

                row_barcodes = []
                for raw_barcode in raw_barcodes:
                    barcode = str(raw_barcode or "").strip()
                    if not barcode:
                        continue
                    if barcode in seen_barcodes or barcode in row_barcodes:
                        raise ValueError(f"Duplicate barcode: {barcode}")
                    if BookCopy.objects.filter(
                        institution=institution, barcode=barcode
                    ).exists():
                        raise ValueError(f"Barcode already exists: {barcode}")
                    row_barcodes.append(barcode)

                for barcode in row_barcodes:
                    BookCopy.objects.create(
                        institution=institution,
                        campus=campus,
                        book=book,
                        barcode=barcode,
                        accession_number=str(row.get("accession_number") or "").strip(),
                        shelf_location=str(row.get("shelf_location") or "").strip(),
                        acquisition_date=acquisition_date,
                        acquisition_cost=acquisition_cost,
                        created_by=actor,
                        updated_by=actor,
                    )
                seen_barcodes.update(row_barcodes)
                imported_book_ids.add(book.pk)
                imported_copies += len(row_barcodes)
        except Exception as exc:
            failed_rows += 1
            errors.append({"row": index, "error": str(exc)})

    if not imported_book_ids:
        status = CatalogueImportBatch.Status.FAILED
    elif failed_rows:
        status = CatalogueImportBatch.Status.PARTIAL
    else:
        status = CatalogueImportBatch.Status.COMPLETED
    CatalogueImportBatch.objects.filter(pk=batch.pk).update(
        status=status,
        imported_books=len(imported_book_ids),
        imported_copies=imported_copies,
        failed_rows=failed_rows,
        error_log=errors,
    )
    batch.refresh_from_db()
    return batch


def parse_catalogue_csv(uploaded, *, max_rows=5000):
    size = int(getattr(uploaded, "size", 0) or 0)
    max_bytes = int(getattr(settings, "DOCUMENT_UPLOAD_MAX_BYTES", 10 * 1024 * 1024))
    if size > max_bytes:
        raise ValidationError({"file": "The catalogue file is too large."})
    raw = uploaded.read()
    if len(raw) > max_bytes:
        raise ValidationError({"file": "The catalogue file is too large."})
    if b"\x00" in raw:
        raise ValidationError({"file": "The catalogue file contains invalid binary content."})
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError({"file": "The catalogue file must be UTF-8 encoded."}) from exc
    reader = csv.DictReader(io.StringIO(text))
    headers = [str(header).strip() for header in reader.fieldnames or []]
    if "title" not in headers:
        raise ValidationError({"file": "The catalogue CSV must include a title column."})
    rows = []
    for _index, row in enumerate(reader, start=1):
        if len(rows) >= max_rows:
            raise ValidationError({"file": f"The catalogue file exceeds {max_rows} rows."})
        normalized = {
            str(key).strip(): str(value or "").strip()
            for key, value in row.items()
            if key is not None
        }
        if not any(normalized.values()):
            continue
        if "copy_barcodes" in normalized:
            if normalized["copy_barcodes"]:
                normalized["copy_barcodes"] = [
                    value.strip()
                    for value in normalized["copy_barcodes"].replace("|", ";").split(";")
                    if value.strip()
                ]
            else:
                normalized["copy_barcodes"] = []
        rows.append(normalized)
    if not rows:
        raise ValidationError({"file": "The catalogue file has no rows."})
    return rows


def import_catalogue_file(
    *, uploaded, source=None, institution, campus=None, actor=None, max_rows=5000
):
    rows = parse_catalogue_csv(uploaded, max_rows=max_rows)
    resolved_source = str(source or getattr(uploaded, "name", "") or "").strip()
    if not resolved_source:
        raise ValidationError({"file": "A catalogue file name is required."})
    return import_catalogue(
        rows=rows,
        source=resolved_source[:120],
        institution=institution,
        campus=campus,
        actor=actor,
    )


def _xml_local_name(tag):
    return tag.rsplit("}", 1)[-1]


def _xml_text(element):
    return " ".join("".join(element.itertext()).split())


def _marc_subfields(field, code):
    values = []
    for child in field:
        if _xml_local_name(child.tag) != "subfield":
            continue
        if str(child.attrib.get("code", "")).strip() != code:
            continue
        text = _xml_text(child)
        if text:
            values.append(text)
    return values


def parse_marc_xml(uploaded, *, max_records=5000):
    size = int(getattr(uploaded, "size", 0) or 0)
    max_bytes = int(getattr(settings, "DOCUMENT_UPLOAD_MAX_BYTES", 10 * 1024 * 1024))
    if size > max_bytes:
        raise ValidationError({"file": "The MARC file is too large."})
    raw = uploaded.read()
    if len(raw) > max_bytes:
        raise ValidationError({"file": "The MARC file is too large."})
    lowered = raw.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        raise ValidationError({"file": "The MARC file contains unsupported XML declarations."})
    try:
        text = raw.decode("utf-8-sig")
        root = ET.fromstring(text)
    except (UnicodeDecodeError, ET.ParseError, ValueError) as exc:
        raise ValidationError({"file": "The MARC file must be valid UTF-8 XML."}) from exc

    rows = []
    for record in root.iter():
        if _xml_local_name(record.tag) != "record":
            continue
        if len(rows) >= max_records:
            raise ValidationError({"file": f"The MARC file exceeds {max_records} records."})
        row = {
            "title": "",
            "author": "",
            "isbn": "",
            "publisher": "",
            "subject": "",
            "edition": "",
            "language": "",
            "description": "",
            "copy_barcodes": [],
        }
        control_language = ""
        for element in record:
            name = _xml_local_name(element.tag)
            if name == "controlfield" and str(element.attrib.get("tag", "")).strip() == "008":
                value = "".join(element.itertext())
                if len(value) >= 38:
                    control_language = value[35:38].strip()
                continue
            if name != "datafield":
                continue
            tag = str(element.attrib.get("tag", "")).strip()
            if tag == "245":
                title_parts = _marc_subfields(element, "a") + _marc_subfields(element, "b")
                title = " ".join(title_parts).strip(" /:.;")
                if title:
                    row["title"] = title
                statement = _marc_subfields(element, "c")
                if statement and not row["author"]:
                    row["author"] = statement[0]
            elif tag in {"100", "110", "111"}:
                values = _marc_subfields(element, "a")
                if values and not row["author"]:
                    row["author"] = values[0]
            elif tag == "020" and not row["isbn"]:
                values = _marc_subfields(element, "a")
                if values:
                    row["isbn"] = values[0].split("(")[0].strip()
            elif tag in {"260", "264"}:
                publishers = _marc_subfields(element, "b")
                dates = _marc_subfields(element, "c")
                publisher = " ".join(publishers + dates).strip(" ,;")
                if publisher and not row["publisher"]:
                    row["publisher"] = publisher
            elif tag in {"600", "610", "611", "650", "651"}:
                subjects = _marc_subfields(element, "a")
                if subjects:
                    row["subject"] = "; ".join(
                        value for value in [row["subject"], *subjects] if value
                    )
            elif tag == "250" and not row["edition"]:
                values = _marc_subfields(element, "a")
                if values:
                    row["edition"] = values[0]
            elif tag == "041" and not row["language"]:
                values = _marc_subfields(element, "a")
                if values:
                    row["language"] = values[0]
            elif tag == "500":
                values = _marc_subfields(element, "a")
                if values:
                    row["description"] = " ".join(
                        value for value in [row["description"], *values] if value
                    )
            elif tag == "999":
                row["copy_barcodes"].extend(_marc_subfields(element, "a"))
        if not row["language"]:
            row["language"] = control_language
        if any(str(value).strip() for key, value in row.items() if key != "copy_barcodes"):
            rows.append(row)
    if not rows:
        raise ValidationError({"file": "The MARC file has no records."})
    return rows


def import_marc_catalogue_file(
    *, uploaded, source=None, institution, campus=None, actor=None, max_records=5000
):
    rows = parse_marc_xml(uploaded, max_records=max_records)
    resolved_source = str(source or getattr(uploaded, "name", "") or "").strip()
    if not resolved_source:
        raise ValidationError({"file": "A MARC file name is required."})
    return import_catalogue(
        rows=rows,
        source=resolved_source[:120],
        institution=institution,
        campus=campus,
        actor=actor,
    )


def validate_external_url(value):
    url = str(value or "").strip()
    if not url:
        return ""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    local_hosts = {"localhost", "127.0.0.1", "::1"}
    if (
        parsed.scheme != "https"
        or not host
        or parsed.username
        or parsed.password
        or host in local_hosts
        or host.startswith("127.")
        or host.startswith("192.168.")
        or host.startswith("10.")
        or host.endswith(".local")
    ):
        raise ValidationError(
            {"external_url": "External resources must use a public HTTPS URL."}
        )
    return url


LIBRARY_WEBHOOK_NOTIFICATION_STATUSES = {
    "sent": Notification.Status.SENT,
    "delivered": Notification.Status.SENT,
    "read": Notification.Status.READ,
    "failed": Notification.Status.FAILED,
    "bounced": Notification.Status.FAILED,
}


def verify_library_webhook_signature(*, provider, raw_body, signature):
    secrets = getattr(settings, "LIBRARY_NOTIFICATION_WEBHOOK_SECRETS", {}) or {}
    secret = str(secrets.get(str(provider or "").lower(), "") or "")
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body or b"", hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, str(signature).strip().lower())


def process_library_notification_webhook(*, provider, raw_body, signature, payload):
    provider = str(provider or "").strip().lower()
    if not provider:
        raise ValidationError({"provider": "A notification provider is required."})
    if not verify_library_webhook_signature(
        provider=provider, raw_body=raw_body, signature=signature
    ):
        log_event(
            "library.webhook.rejected",
            target_type="library.LibraryNotificationEvent",
            target_id=None,
            metadata={"provider": provider, "reason": "invalid_signature"},
        )
        raise ValidationError({"detail": "Invalid webhook signature."})
    if not isinstance(payload, dict):
        raise ValidationError({"detail": "The webhook payload must be an object."})
    event_id = str(payload.get("event_id") or "").strip()
    notification_id = str(payload.get("notification") or "").strip()
    status = str(payload.get("status") or "").strip().lower()
    detail = str(payload.get("detail") or "").strip()
    if not event_id:
        raise ValidationError({"event_id": "An event ID is required."})
    if not notification_id:
        raise ValidationError({"notification": "A notification ID is required."})
    if status not in LIBRARY_WEBHOOK_NOTIFICATION_STATUSES:
        raise ValidationError({"status": "Unsupported delivery status."})
    notification = Notification.objects.filter(pk=notification_id).first()
    if notification is None:
        raise ValidationError({"notification": "Unknown notification."})

    with transaction.atomic():
        event, created = LibraryNotificationEvent.objects.get_or_create(
            provider=provider,
            event_id=event_id,
            defaults={
                "notification": notification,
                "status": status,
                "detail": detail,
                "payload": payload,
            },
        )
        if not created:
            return event
        notification_status = LIBRARY_WEBHOOK_NOTIFICATION_STATUSES[status]
        update_fields = {
            "status": notification_status,
            "provider": provider,
            "provider_ref": event_id,
            "updated_at": timezone.now(),
        }
        if notification_status in {Notification.Status.SENT, Notification.Status.READ}:
            update_fields["sent_at"] = timezone.now()
            update_fields["error_message"] = ""
        else:
            update_fields["error_message"] = detail or "Delivery failed."
        Notification.objects.filter(pk=notification.pk).update(**update_fields)
        log_event(
            "library.webhook.received",
            target_type="library.LibraryNotificationEvent",
            target_id=event.pk,
            institution_id=notification.institution_id,
            campus_id=notification.campus_id,
            metadata={
                "provider": provider,
                "event_id": event_id,
                "status": status,
                "notification_id": str(notification.pk),
            },
        )
    return event
