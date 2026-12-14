from __future__ import annotations

import hashlib
import json
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.services import log_event

from .models import JournalEntry, JournalLine, LedgerAccount


class AccountingError(ValueError):
    pass


def _ensure_scope(actor, obj) -> None:
    if actor is None or getattr(actor, "is_superuser", False) or obj is None:
        return
    obj_institution_id = getattr(obj, "institution_id", None)
    model_label = getattr(getattr(obj, "_meta", None), "label", "").lower()
    if obj_institution_id is None and model_label == "institutions.institution":
        obj_institution_id = obj.pk
    if obj_institution_id != getattr(actor, "institution_id", None):
        raise AccountingError("institution_scope_violation")
    campus_id = getattr(obj, "campus_id", None)
    actor_campus_id = getattr(actor, "campus_id", None)
    if campus_id is not None and actor_campus_id not in (None, campus_id):
        raise AccountingError("campus_scope_violation")


def _normalize_amount(value, field: str) -> Decimal:
    amount = Decimal(str(value or "0"))
    if amount < Decimal("0.00"):
        raise AccountingError(f"{field}_negative")
    return amount


def _resolve_lines(*, actor, institution, lines) -> list[dict]:
    if not lines:
        raise AccountingError("journal_requires_lines")
    normalized: list[dict] = []
    seen_accounts: set[str] = set()
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")
    for line in lines:
        account = line.get("account")
        if isinstance(account, str):
            try:
                account = LedgerAccount.objects.get(pk=account)
            except LedgerAccount.DoesNotExist as exc:
                raise AccountingError("account_not_found") from exc
        if not isinstance(account, LedgerAccount):
            raise AccountingError("account_required")
        _ensure_scope(actor, account)
        if account.institution_id != institution.id:
            raise AccountingError("account_institution_mismatch")
        if not account.is_active:
            raise AccountingError("account_inactive")
        account_key = str(account.pk)
        if account_key in seen_accounts:
            raise AccountingError("duplicate_journal_account")
        seen_accounts.add(account_key)
        debit = _normalize_amount(line.get("debit", "0"), "debit")
        credit = _normalize_amount(line.get("credit", "0"), "credit")
        if debit > Decimal("0.00") and credit > Decimal("0.00"):
            raise AccountingError("journal_line_double_sided")
        if debit == Decimal("0.00") and credit == Decimal("0.00"):
            raise AccountingError("journal_line_empty")
        total_debit += debit
        total_credit += credit
        normalized.append(
            {
                "account": account,
                "debit": debit,
                "credit": credit,
                "memo": str(line.get("memo", ""))[:255],
            }
        )
    if total_debit != total_credit:
        raise AccountingError("journal_not_balanced")
    return normalized


def _existing_entry(*, institution, idempotency_key):
    if not idempotency_key:
        return None
    return (
        JournalEntry.objects.select_for_update()
        .filter(institution=institution, idempotency_key=idempotency_key)
        .first()
    )


def _line_fingerprint(line):
    account = line["account"]
    account_id = str(getattr(account, "pk", account))
    return {
        "account": account_id,
        "debit": f"{line['debit']:.2f}",
        "credit": f"{line['credit']:.2f}",
        "memo": line["memo"],
    }


def _payload_fingerprint(
    *,
    institution_id,
    campus_id,
    entry_date,
    normalized_lines,
    description,
    reference,
    source_type,
    source_id,
):
    payload = {
        "institution_id": str(institution_id),
        "campus_id": str(campus_id) if campus_id else None,
        "entry_date": str(entry_date),
        "description": description or "",
        "reference": reference or "",
        "source_type": source_type or "",
        "source_id": str(source_id or ""),
        "lines": sorted(
            [_line_fingerprint(line) for line in normalized_lines],
            key=lambda line: line["account"],
        ),
    }
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _entry_fingerprint(entry):
    return _payload_fingerprint(
        institution_id=entry.institution_id,
        campus_id=entry.campus_id,
        entry_date=entry.entry_date,
        normalized_lines=[
            {
                "account": line.account_id,
                "debit": line.debit,
                "credit": line.credit,
                "memo": line.memo,
            }
            for line in entry.lines.all()
        ],
        description=entry.description,
        reference=entry.reference,
        source_type=entry.source_type,
        source_id=entry.source_id,
    )


def _create_entry(
    *,
    actor,
    institution,
    entry_date,
    normalized_lines,
    description,
    reference,
    campus,
    source_type,
    source_id,
    idempotency_key,
    status,
):
    _ensure_scope(actor, institution)
    _ensure_scope(actor, campus)
    entry = JournalEntry.objects.create(
        institution=institution,
        campus=campus,
        reference=str(reference or "")[:120],
        description=description or "",
        entry_date=entry_date,
        posted_by=actor,
        source_type=str(source_type or "")[:60],
        source_id=str(source_id or "")[:64],
        idempotency_key=str(idempotency_key or "")[:120],
        status=status,
        posted_at=timezone.now() if status == JournalEntry.Status.POSTED else None,
    )
    JournalLine.objects.bulk_create(
        [
            JournalLine(
                entry=entry,
                account=line["account"],
                debit=line["debit"],
                credit=line["credit"],
                memo=line["memo"],
            )
            for line in normalized_lines
        ]
    )
    return entry


@transaction.atomic
def create_journal_entry(
    *,
    actor,
    institution,
    entry_date,
    lines,
    description="",
    reference="",
    campus=None,
    source_type="",
    source_id="",
    idempotency_key="",
):
    normalized_lines = _resolve_lines(actor=actor, institution=institution, lines=lines)
    fingerprint = _payload_fingerprint(
        institution_id=institution.id,
        campus_id=getattr(campus, "pk", None),
        entry_date=entry_date,
        normalized_lines=normalized_lines,
        description=description,
        reference=reference,
        source_type=source_type,
        source_id=source_id,
    )
    existing = _existing_entry(institution=institution, idempotency_key=idempotency_key)
    if existing:
        if _entry_fingerprint(existing) != fingerprint:
            raise AccountingError("idempotency_key_conflict")
        return existing, False
    try:
        with transaction.atomic():
            entry = _create_entry(
                actor=actor,
                institution=institution,
                entry_date=entry_date,
                normalized_lines=normalized_lines,
                description=description,
                reference=reference,
                campus=campus,
                source_type=source_type,
                source_id=source_id,
                idempotency_key=idempotency_key,
                status=JournalEntry.Status.DRAFT,
            )
    except IntegrityError:
        if not idempotency_key:
            raise
        existing = JournalEntry.objects.filter(
            institution=institution, idempotency_key=idempotency_key
        ).first()
        if existing is None or _entry_fingerprint(existing) != fingerprint:
            raise AccountingError("idempotency_key_conflict") from None
        return existing, False
    log_event(
        "accounting.journal_created",
        actor=actor,
        target_type="accounting.JournalEntry",
        target_id=entry.pk,
        institution_id=institution.id,
        campus_id=getattr(campus, "id", None),
        metadata={"reference": reference, "source_type": source_type},
    )
    return entry, True


@transaction.atomic
def post_journal_entry(
    *,
    actor,
    institution,
    entry_date,
    lines,
    description="",
    reference="",
    campus=None,
    source_type="",
    source_id="",
    idempotency_key="",
):
    normalized_lines = _resolve_lines(actor=actor, institution=institution, lines=lines)
    fingerprint = _payload_fingerprint(
        institution_id=institution.id,
        campus_id=getattr(campus, "pk", None),
        entry_date=entry_date,
        normalized_lines=normalized_lines,
        description=description,
        reference=reference,
        source_type=source_type,
        source_id=source_id,
    )
    existing = _existing_entry(institution=institution, idempotency_key=idempotency_key)
    if existing:
        if _entry_fingerprint(existing) != fingerprint:
            raise AccountingError("idempotency_key_conflict")
        return existing, False
    try:
        with transaction.atomic():
            entry = _create_entry(
                actor=actor,
                institution=institution,
                entry_date=entry_date,
                normalized_lines=normalized_lines,
                description=description,
                reference=reference,
                campus=campus,
                source_type=source_type,
                source_id=source_id,
                idempotency_key=idempotency_key,
                status=JournalEntry.Status.POSTED,
            )
    except IntegrityError:
        if not idempotency_key:
            raise
        existing = JournalEntry.objects.filter(
            institution=institution, idempotency_key=idempotency_key
        ).first()
        if existing is None or _entry_fingerprint(existing) != fingerprint:
            raise AccountingError("idempotency_key_conflict") from None
        return existing, False
    log_event(
        "accounting.journal_posted",
        actor=actor,
        target_type="accounting.JournalEntry",
        target_id=entry.pk,
        institution_id=institution.id,
        campus_id=getattr(campus, "id", None),
        metadata={
            "reference": reference,
            "source_type": source_type,
            "source_id": str(source_id or ""),
        },
    )
    return entry, True


@transaction.atomic
def approve_journal_entry(*, actor, entry: JournalEntry):
    _ensure_scope(actor, entry)
    entry = JournalEntry.objects.select_for_update().get(pk=entry.pk)
    if entry.status == JournalEntry.Status.POSTED:
        return entry
    if entry.status != JournalEntry.Status.DRAFT:
        raise AccountingError("journal_not_approvable")
    _resolve_lines(
        actor=actor,
        institution=entry.institution,
        lines=[
            {
                "account": line.account,
                "debit": line.debit,
                "credit": line.credit,
                "memo": line.memo,
            }
            for line in entry.lines.select_related("account")
        ],
    )
    entry.status = JournalEntry.Status.POSTED
    entry.posted_at = timezone.now()
    entry.save(update_fields=["status", "posted_at", "updated_at"])
    log_event(
        "accounting.journal_posted",
        actor=actor,
        target_type="accounting.JournalEntry",
        target_id=entry.pk,
        institution_id=entry.institution_id,
        campus_id=entry.campus_id,
        metadata={"reference": entry.reference, "source_type": entry.source_type},
    )
    return entry
