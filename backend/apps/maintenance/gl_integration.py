from decimal import Decimal

from django.conf import settings
from django.utils import timezone

from apps.accounting.models import LedgerAccount
from apps.accounting.services import post_journal_entry


def _resolve_account(institution_id, setting_name):
    code = getattr(settings, setting_name, "")
    if not code:
        return None
    return LedgerAccount.objects.filter(
        institution_id=institution_id, code=code, is_active=True
    ).first()


def post_work_order_to_gl(*, work_order, actor=None):
    if not getattr(settings, "MAINTENANCE_GL_POSTING_ENABLED", False):
        return None
    amount = work_order.actual_cost
    if amount is None:
        amount = work_order.parts_cost
    amount = Decimal(str(amount or "0.00"))
    if amount <= 0:
        return None
    expense = _resolve_account(
        work_order.institution_id, "MAINTENANCE_GL_EXPENSE_ACCOUNT"
    )
    payable = _resolve_account(
        work_order.institution_id, "MAINTENANCE_GL_PAYABLE_ACCOUNT"
    )
    if expense is None or payable is None:
        return None
    entry_date = (
        timezone.localdate(work_order.completed_at)
        if work_order.completed_at
        else timezone.localdate()
    )
    journal, _ = post_journal_entry(
        actor=actor,
        institution=work_order.institution,
        campus=work_order.campus,
        entry_date=entry_date,
        description=f"Maintenance work order {work_order.pk}: {work_order.title}",
        reference=f"WO-{work_order.pk}",
        source_type="maintenance.WorkOrder",
        source_id=str(work_order.pk),
        idempotency_key=f"maintenance-work-order-{work_order.pk}",
        lines=[
            {
                "account": expense,
                "debit": amount,
                "credit": "0.00",
                "memo": "Maintenance expense",
            },
            {
                "account": payable,
                "debit": "0.00",
                "credit": amount,
                "memo": "Maintenance payable",
            },
        ],
    )
    return journal
