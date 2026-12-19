"""Per-user pricing helpers for public estimates and tenant renewals."""

from collections.abc import Iterable
from decimal import Decimal

from apps.saas.models import (
    SaasModule,
    SaasPlan,
    Tenant,
    TenantMembership,
    TenantModule,
)

ANNUAL_BILLING_MONTHS = 10


def plan_monthly_user_rate(plan: SaasPlan) -> Decimal:
    """Sum the monthly per-user rates for a plan's included modules."""
    return module_monthly_user_rate(plan.included_modules or [])


def module_monthly_user_rate(module_codes: Iterable[str]) -> Decimal:
    """Sum monthly per-user rates for a set of licensed module codes."""
    rates = SaasModule.objects.filter(code__in=module_codes).values_list(
        "monthly_price", flat=True
    )
    return sum(rates, Decimal("0.00"))


def active_workspace_users(tenant: Tenant) -> int:
    return TenantMembership.objects.filter(tenant=tenant, status="active").count()


def plan_charge(plan: SaasPlan, *, user_count: int, cycle: str) -> Decimal:
    months = ANNUAL_BILLING_MONTHS if cycle == "yearly" else 1
    return plan_monthly_user_rate(plan) * max(user_count, 0) * months


def tenant_charge(
    tenant: Tenant, *, cycle: str, plan: SaasPlan | None = None
) -> Decimal:
    selected_plan = plan or tenant.plan
    module_codes = set(selected_plan.included_modules or []) if selected_plan else set()
    module_codes.update(
        TenantModule.objects.filter(tenant=tenant, is_enabled=True).values_list(
            "module__code", flat=True
        )
    )
    months = ANNUAL_BILLING_MONTHS if cycle == "yearly" else 1
    return (
        module_monthly_user_rate(module_codes)
        * active_workspace_users(tenant)
        * months
    )
