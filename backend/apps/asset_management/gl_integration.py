from decimal import Decimal

from django.conf import settings
from django.utils import timezone

from apps.accounting.models import JournalEntry, LedgerAccount
from apps.accounting.services import post_journal_entry

from .policy import resolve_asset_accounting_policy


def _resolve_account(account, institution_id, setting_name):
    if account is not None and account.institution_id == institution_id and account.is_active:
        return account
    code = getattr(settings, setting_name, "")
    if not code:
        return None
    return LedgerAccount.objects.filter(
        institution_id=institution_id, code=code, is_active=True
    ).first()


def _post_entry(
    *,
    actor,
    institution,
    campus,
    entry_date,
    description,
    reference,
    source_type,
    source_id,
    idempotency_key,
    lines,
):
    return post_journal_entry(
        actor=actor,
        institution=institution,
        campus=campus,
        entry_date=entry_date,
        description=description,
        reference=reference,
        source_type=source_type,
        source_id=source_id,
        idempotency_key=idempotency_key,
        lines=lines,
    )


def post_depreciation_to_gl(*, entry, actor=None):
    if not getattr(settings, "ASSET_GL_POSTING_ENABLED", False):
        return None
    policy = resolve_asset_accounting_policy(
        institution=entry.asset.institution,
        campus=entry.asset.campus,
        as_of=entry.period,
    )
    expense = _resolve_account(
        policy.depreciation_expense_account,
        entry.institution_id,
        "ASSET_GL_DEPRECIATION_EXPENSE_ACCOUNT",
    )
    accumulated = _resolve_account(
        policy.accumulated_depreciation_account,
        entry.institution_id,
        "ASSET_GL_ACCUMULATED_DEPRECIATION_ACCOUNT",
    )
    if expense is None or accumulated is None:
        return None
    journal, _ = _post_entry(
        actor=actor,
        institution=entry.asset.institution,
        campus=entry.asset.campus,
        entry_date=entry.period,
        description=f"Depreciation {entry.asset.asset_tag} {entry.period.isoformat()}",
        reference=entry.asset.asset_tag,
        source_type="asset_management.AssetDepreciation",
        source_id=str(entry.id),
        idempotency_key=f"asset-depreciation-{entry.id}",
        lines=[
            {
                "account": expense,
                "debit": entry.amount,
                "credit": "0.00",
                "memo": "Depreciation expense",
            },
            {
                "account": accumulated,
                "debit": "0.00",
                "credit": entry.amount,
                "memo": "Accumulated depreciation",
            },
        ],
    )
    return journal


def post_disposal_to_gl(*, asset, disposal_request, actor=None):
    if not getattr(settings, "ASSET_GL_POSTING_ENABLED", False):
        return None
    if asset.purchase_cost is None:
        return None
    policy = resolve_asset_accounting_policy(
        institution=asset.institution,
        campus=asset.campus,
        as_of=asset.disposal_date,
    )
    accumulated_account = _resolve_account(
        policy.accumulated_depreciation_account,
        asset.institution_id,
        "ASSET_GL_ACCUMULATED_DEPRECIATION_ACCOUNT",
    )
    asset_cost_account = _resolve_account(
        policy.asset_cost_account,
        asset.institution_id,
        "ASSET_GL_ASSET_COST_ACCOUNT",
    )
    loss_account = _resolve_account(
        policy.disposal_loss_account,
        asset.institution_id,
        "ASSET_GL_DISPOSAL_LOSS_ACCOUNT",
    )
    if accumulated_account is None or asset_cost_account is None or loss_account is None:
        return None

    cost = Decimal(str(asset.purchase_cost))
    if cost <= 0:
        return None
    accumulated = min(Decimal(str(asset.accumulated_depreciation or 0)), cost)
    loss = cost - accumulated
    lines = []
    if accumulated > 0:
        lines.append(
            {
                "account": accumulated_account,
                "debit": accumulated,
                "credit": "0.00",
                "memo": "Accumulated depreciation",
            }
        )
    if loss > 0:
        lines.append(
            {
                "account": loss_account,
                "debit": loss,
                "credit": "0.00",
                "memo": "Loss on disposal",
            }
        )
    lines.append(
        {
            "account": asset_cost_account,
            "debit": "0.00",
            "credit": cost,
            "memo": "Asset cost",
        }
    )
    debit_total = sum((Decimal(str(line["debit"])) for line in lines), Decimal("0.00"))
    credit_total = sum((Decimal(str(line["credit"])) for line in lines), Decimal("0.00"))
    if debit_total != credit_total:
        return None
    journal, _ = _post_entry(
        actor=actor,
        institution=asset.institution,
        campus=asset.campus,
        entry_date=asset.disposal_date or timezone.localdate(),
        description=f"Disposal {asset.asset_tag}",
        reference=asset.asset_tag,
        source_type="asset_management.AssetDisposalRequest",
        source_id=str(disposal_request.id),
        idempotency_key=f"asset-disposal-{disposal_request.id}",
        lines=lines,
    )
    return journal


def post_disposal_proceeds_to_gl(*, disposal_request, actor=None):
    if not getattr(settings, "ASSET_GL_POSTING_ENABLED", False):
        return None
    if disposal_request.proceeds_amount is None:
        return None
    journal = disposal_request.journal_entry
    if journal is None or journal.status != JournalEntry.Status.POSTED:
        return None

    proceeds = Decimal(str(disposal_request.proceeds_amount))
    if proceeds <= 0:
        return None

    asset = disposal_request.asset
    policy = resolve_asset_accounting_policy(
        institution=asset.institution,
        campus=asset.campus,
        as_of=asset.disposal_date or timezone.localdate(),
    )
    proceeds_account = _resolve_account(
        policy.disposal_proceeds_account,
        asset.institution_id,
        "ASSET_GL_DISPOSAL_PROCEEDS_ACCOUNT",
    )
    if proceeds_account is None:
        return None

    loss_line = journal.lines.filter(memo="Loss on disposal").first()
    posted_loss = Decimal(str(loss_line.debit)) if loss_line is not None else Decimal("0.00")
    loss_credit = min(proceeds, posted_loss)
    gain = proceeds - loss_credit

    lines = [
        {
            "account": proceeds_account,
            "debit": proceeds,
            "credit": "0.00",
            "memo": "Disposal proceeds",
        }
    ]
    if loss_credit > 0 and loss_line is not None:
        lines.append(
            {
                "account": loss_line.account,
                "debit": "0.00",
                "credit": loss_credit,
                "memo": "Disposal proceeds applied to loss",
            }
        )
    if gain > 0:
        gain_account = _resolve_account(
            policy.disposal_gain_account,
            asset.institution_id,
            "ASSET_GL_DISPOSAL_GAIN_ACCOUNT",
        )
        if gain_account is None:
            return None
        lines.append(
            {
                "account": gain_account,
                "debit": "0.00",
                "credit": gain,
                "memo": "Gain on disposal",
            }
        )

    debit_total = sum((Decimal(str(line["debit"])) for line in lines), Decimal("0.00"))
    credit_total = sum((Decimal(str(line["credit"])) for line in lines), Decimal("0.00"))
    if debit_total != credit_total:
        return None

    proceeds_journal, _ = _post_entry(
        actor=actor,
        institution=asset.institution,
        campus=asset.campus,
        entry_date=asset.disposal_date or timezone.localdate(),
        description=f"Disposal proceeds {asset.asset_tag}",
        reference=asset.asset_tag,
        source_type="asset_management.AssetDisposalRequest",
        source_id=str(disposal_request.id),
        idempotency_key=f"asset-disposal-proceeds-{disposal_request.id}",
        lines=lines,
    )
    return proceeds_journal
