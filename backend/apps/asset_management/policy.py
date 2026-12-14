from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from apps.accounting.models import LedgerAccount

from .models import Asset, AssetAccountingPolicy

ACCOUNT_FIELD_SETTINGS = {
    "depreciation_expense_account": "ASSET_GL_DEPRECIATION_EXPENSE_ACCOUNT",
    "accumulated_depreciation_account": "ASSET_GL_ACCUMULATED_DEPRECIATION_ACCOUNT",
    "asset_cost_account": "ASSET_GL_ASSET_COST_ACCOUNT",
    "disposal_loss_account": "ASSET_GL_DISPOSAL_LOSS_ACCOUNT",
    "disposal_proceeds_account": "ASSET_GL_DISPOSAL_PROCEEDS_ACCOUNT",
    "disposal_gain_account": "ASSET_GL_DISPOSAL_GAIN_ACCOUNT",
}


class PolicyError(ValueError):
    pass


def validate_policy_governance(policy: AssetAccountingPolicy) -> None:
    if policy.campus_id and policy.campus.institution_id != policy.institution_id:
        raise PolicyError("The campus is outside the institution scope.")
    for field in ACCOUNT_FIELD_SETTINGS:
        account = getattr(policy, field)
        if account is not None and (
            account.institution_id != policy.institution_id or not account.is_active
        ):
            raise PolicyError(f"The {field} must be active and in the policy institution.")
    if policy.status != AssetAccountingPolicy.Status.APPROVED or not policy.is_active:
        return
    end_date = policy.effective_to or date.max
    overlapping = (
        AssetAccountingPolicy.objects.filter(
            institution_id=policy.institution_id,
            campus_id=policy.campus_id,
            status=AssetAccountingPolicy.Status.APPROVED,
            is_active=True,
            effective_from__lte=end_date,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=policy.effective_from))
        .exclude(pk=policy.pk)
        .exists()
    )
    if overlapping:
        raise PolicyError("An approved active policy already covers this effective window.")


def approve_asset_accounting_policy(
    *, policy: AssetAccountingPolicy, actor=None
) -> AssetAccountingPolicy:
    if policy.status != AssetAccountingPolicy.Status.DRAFT:
        raise PolicyError("Only draft policies can be approved.")
    if actor is not None and not getattr(actor, "is_superuser", False):
        if policy.created_by_id is not None and policy.created_by_id == actor.pk:
            raise PolicyError("A policy cannot be approved by its creator.")
    policy.status = AssetAccountingPolicy.Status.APPROVED
    policy.is_active = True
    policy.approved_by = actor
    policy.approved_at = timezone.now()
    policy.updated_by = actor
    validate_policy_governance(policy)
    policy.save(
        update_fields=[
            "status",
            "is_active",
            "approved_by",
            "approved_at",
            "updated_by",
            "updated_at",
        ]
    )
    return policy


def retire_asset_accounting_policy(
    *, policy: AssetAccountingPolicy, actor=None
) -> AssetAccountingPolicy:
    if policy.status != AssetAccountingPolicy.Status.APPROVED:
        raise PolicyError("Only approved policies can be retired.")
    policy.status = AssetAccountingPolicy.Status.RETIRED
    policy.is_active = False
    policy.updated_by = actor
    policy.save(update_fields=["status", "is_active", "updated_by", "updated_at"])
    return policy


@dataclass
class ResolvedAssetAccountingPolicy:
    source: str
    code: str
    name: str
    depreciation_method: str
    useful_life_months: int | None
    residual_value: Decimal
    depreciation_expense_account: LedgerAccount | None
    accumulated_depreciation_account: LedgerAccount | None
    asset_cost_account: LedgerAccount | None
    disposal_loss_account: LedgerAccount | None
    disposal_proceeds_account: LedgerAccount | None
    disposal_gain_account: LedgerAccount | None
    effective_from: Any = None
    effective_to: Any = None
    is_active: bool = True
    status: str = AssetAccountingPolicy.Status.APPROVED
    policy_id: Any = None


def _as_decimal(value):
    try:
        return Decimal(str(value if value is not None else "0"))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")


def _as_positive_int(value):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _default_method():
    method = str(getattr(settings, "ASSET_DEFAULT_DEPRECIATION_METHOD", "none")).strip().lower()
    allowed = {choice[0] for choice in Asset.DepreciationMethod.choices}
    return method if method in allowed else Asset.DepreciationMethod.NONE


def _setting_account(institution_id, setting_name):
    code = str(getattr(settings, setting_name, "") or "").strip()
    if not code:
        return None
    return LedgerAccount.objects.filter(
        institution_id=institution_id, code=code, is_active=True
    ).first()


def _settings_policy(*, institution, campus, as_of):
    institution_id = institution.pk if institution is not None else None
    accounts = {
        field: _setting_account(institution_id, setting_name)
        for field, setting_name in ACCOUNT_FIELD_SETTINGS.items()
    }
    return ResolvedAssetAccountingPolicy(
        source="settings",
        code=str(getattr(settings, "ASSET_ACCOUNTING_POLICY_CODE", "DEFAULT") or "DEFAULT"),
        name=str(
            getattr(settings, "ASSET_ACCOUNTING_POLICY_NAME", "Default Asset Accounting Policy")
            or "Default Asset Accounting Policy"
        ),
        depreciation_method=_default_method(),
        useful_life_months=_as_positive_int(
            getattr(settings, "ASSET_DEFAULT_USEFUL_LIFE_MONTHS", None)
        ),
        residual_value=_as_decimal(getattr(settings, "ASSET_DEFAULT_RESIDUAL_VALUE", "0")),
        effective_from=as_of,
        effective_to=None,
        is_active=True,
        status=AssetAccountingPolicy.Status.APPROVED,
        **accounts,
    )


def _effective_policy(*, institution, campus, effective_date):
    queryset = (
        AssetAccountingPolicy.objects.filter(
            institution=institution,
            is_active=True,
            status=AssetAccountingPolicy.Status.APPROVED,
            effective_from__lte=effective_date,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=effective_date))
        .order_by("-effective_from", "-created_at")
    )
    if campus is not None:
        campus_specific = queryset.filter(campus=campus).first()
        if campus_specific is not None:
            return campus_specific
    return queryset.filter(campus__isnull=True).first()


def _model_policy(policy, *, institution_id):
    accounts = {}
    for field, setting_name in ACCOUNT_FIELD_SETTINGS.items():
        account = getattr(policy, field)
        if account is None or account.institution_id != institution_id or not account.is_active:
            account = _setting_account(institution_id, setting_name)
        accounts[field] = account
    return ResolvedAssetAccountingPolicy(
        source="database",
        code=policy.code,
        name=policy.name,
        depreciation_method=policy.depreciation_method,
        useful_life_months=policy.useful_life_months,
        residual_value=_as_decimal(policy.residual_value),
        effective_from=policy.effective_from,
        effective_to=policy.effective_to,
        is_active=policy.is_active,
        status=policy.status,
        policy_id=policy.pk,
        **accounts,
    )


def ensure_default_asset_accounting_policy(*, institution, campus=None, as_of=None, actor=None):
    if institution is None:
        raise ValueError("An institution is required to create an asset accounting policy.")
    effective_date = as_of or timezone.localdate()
    existing = _effective_policy(
        institution=institution, campus=campus, effective_date=effective_date
    )
    if existing is not None:
        return existing

    fallback = _settings_policy(institution=institution, campus=campus, as_of=effective_date)
    base_code = fallback.code.strip().upper() or "DEFAULT"
    code = base_code if campus is None else f"{base_code}-{campus.code}".upper()
    defaults = {
        "campus": campus,
        "name": fallback.name,
        "effective_from": effective_date,
        "effective_to": None,
        "is_active": True,
        "status": AssetAccountingPolicy.Status.APPROVED,
        "approved_by": actor,
        "approved_at": timezone.now() if actor is not None else None,
        "depreciation_method": fallback.depreciation_method,
        "useful_life_months": fallback.useful_life_months,
        "residual_value": fallback.residual_value,
        "created_by": actor,
        "updated_by": actor,
    }
    defaults.update(
        {
            field: getattr(fallback, field)
            for field in ACCOUNT_FIELD_SETTINGS
            if getattr(fallback, field) is not None
        }
    )
    policy, created = AssetAccountingPolicy.objects.get_or_create(
        institution=institution, code=code, defaults=defaults
    )
    if not created:
        for field, value in defaults.items():
            setattr(policy, field, value)
        policy.updated_at = timezone.now()
        policy.save(
            update_fields=[
                *defaults.keys(),
                "updated_at",
            ]
        )
    return policy


def resolve_asset_accounting_policy(
    *, institution, campus=None, as_of=None, create_default=False, actor=None
):
    effective_date = as_of or timezone.localdate()
    if institution is None:
        return _settings_policy(institution=None, campus=campus, as_of=effective_date)
    policy = _effective_policy(
        institution=institution, campus=campus, effective_date=effective_date
    )
    if policy is None and create_default:
        policy = ensure_default_asset_accounting_policy(
            institution=institution, campus=campus, as_of=effective_date, actor=actor
        )
    if policy is not None:
        return _model_policy(policy, institution_id=institution.pk)
    return _settings_policy(institution=institution, campus=campus, as_of=effective_date)


def serialize_resolved_policy(policy):
    def account_payload(account):
        if account is None:
            return None
        return {
            "id": str(account.id),
            "code": account.code,
            "name": account.name,
            "account_type": account.account_type,
        }

    return {
        "source": policy.source,
        "code": policy.code,
        "name": policy.name,
        "effective_from": str(policy.effective_from) if policy.effective_from else None,
        "effective_to": str(policy.effective_to) if policy.effective_to else None,
        "is_active": policy.is_active,
        "status": getattr(policy, "status", AssetAccountingPolicy.Status.APPROVED),
        "depreciation_method": policy.depreciation_method,
        "useful_life_months": policy.useful_life_months,
        "residual_value": str(policy.residual_value),
        "depreciation_expense_account": account_payload(
            policy.depreciation_expense_account
        ),
        "accumulated_depreciation_account": account_payload(
            policy.accumulated_depreciation_account
        ),
        "asset_cost_account": account_payload(policy.asset_cost_account),
        "disposal_loss_account": account_payload(policy.disposal_loss_account),
        "disposal_proceeds_account": account_payload(policy.disposal_proceeds_account),
        "disposal_gain_account": account_payload(policy.disposal_gain_account),
    }
