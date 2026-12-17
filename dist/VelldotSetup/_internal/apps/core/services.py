"""Shared helpers used across modules."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.db import connection, transaction
from django.utils import timezone

from apps.core.crypto import encrypt_secret
from apps.core.tenancy import ALL_TENANTS, current_tenant, tenant_context


COMPANY_SECRET_KEYS = frozenset(
    {
        "openai_api_key",
        "zoho_client_secret",
        "zoho_refresh_token",
        "mail_password",
        "etims_api_secret",
        "etims_cmc_key",
        "turnstile_secret_key",
        "apple_wallet_certificate_password",
        "apple_wallet_certificate",
        "apple_wallet_wwdr_certificate",
        "google_wallet_private_key",
    }
)

RBAC_MODULES = ("hr", "sales", "accounts", "inventory", "purchasing", "crm", "reports", "settings")
RBAC_ACTIONS = ("view", "create", "edit", "delete", "approve", "export", "manage")
RBAC_ROLE_DEFINITIONS = {
    "admin": ("Administrator", "Full system access"),
    "sales_admin": ("Sales Manager", "Sales and CRM oversight"),
    "sales_rep": ("Sales Representative", "Own quotes and clients"),
    "accounts_admin": ("Accounts Administrator", "Finance and invoicing"),
    "hr_admin": ("HR Administrator", "Human resources management"),
    "hr_viewer": ("HR Viewer", "Read-only HR access"),
    "inventory_admin": ("Inventory Administrator", "Stock and warehouses"),
    "inventory_clerk": ("Inventory Clerk", "Stock movements and counting"),
    "procurement_admin": ("Procurement Administrator", "Purchasing and suppliers"),
    "crm_admin": ("CRM Administrator", "Clients and vendors"),
    "crm_rep": ("CRM Representative", "Client relationship management"),
    "viewer": ("Viewer", "Read-only access across modules"),
    "employee": ("Employee", "HR self-service"),
}
RBAC_ROLE_PERMISSIONS = {
    "admin": {module: set(RBAC_ACTIONS) for module in RBAC_MODULES},
    "sales_admin": {
        "sales": {"view", "create", "edit", "delete", "approve", "export"},
        "crm": {"view", "create", "edit", "delete", "export"},
        "reports": {"view", "export"},
    },
    "sales_rep": {
        "sales": {"view", "create", "edit", "export"},
        "crm": {"view", "create", "edit"},
    },
    "accounts_admin": {
        "accounts": {"view", "create", "edit", "delete", "approve", "export", "manage"},
        "sales": {"view", "export"},
        "purchasing": {"view", "export"},
        "reports": {"view", "export"},
    },
    "hr_admin": {
        "hr": {"view", "create", "edit", "delete", "approve", "export", "manage"},
        "reports": {"view", "export"},
    },
    "hr_viewer": {"hr": {"view", "export"}},
    "inventory_admin": {
        "inventory": {"view", "create", "edit", "delete", "export", "manage"},
        "purchasing": {"view"},
        "reports": {"view", "export"},
    },
    "inventory_clerk": {"inventory": {"view", "create", "edit", "export"}},
    "procurement_admin": {
        "purchasing": {"view", "create", "edit", "delete", "approve", "export", "manage"},
        "inventory": {"view"},
        "accounts": {"view"},
        "reports": {"view", "export"},
    },
    "crm_admin": {
        "crm": {"view", "create", "edit", "delete", "export"},
        "sales": {"view", "create", "edit"},
    },
    "crm_rep": {"crm": {"view", "create", "edit"}},
    "viewer": {module: {"view", "export"} for module in RBAC_MODULES},
    "employee": {"hr": {"view"}},
}


def _settings_tenant():
    tenant = current_tenant()
    if tenant is ALL_TENANTS:
        return None
    return tenant


def get_company_settings() -> dict[str, str]:
    """Return platform defaults merged with the active workspace overrides."""
    from apps.core.models import CompanySetting

    try:
        rows = list(CompanySetting.objects.filter(tenant__isnull=True))
        tenant = _settings_tenant()
        if tenant is not None:
            rows.extend(CompanySetting.objects.filter(tenant=tenant))
        return {row.setting_key: row.setting_value for row in rows}
    except Exception:
        return {}


def save_company_settings(mapping: dict[str, str], *, tenant="current") -> None:
    """Persist settings for the active workspace.

    Pass ``tenant=None`` to update the platform-wide fallback rows.
    """
    from apps.core.models import CompanySetting

    target = _settings_tenant() if tenant == "current" else tenant
    for key, value in mapping.items():
        stored_value = encrypt_secret(value) if key in COMPANY_SECRET_KEYS else value
        CompanySetting.objects.update_or_create(
            tenant=target,
            setting_key=key,
            defaults={"setting_value": stored_value},
        )


def set_company_setting(key: str, value: str, *, tenant="current") -> None:
    save_company_settings({key: value}, tenant=tenant)


CURRENCY_SYMBOLS = {
    "KES": "KSh",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "TZS": "TSh",
    "UGX": "USh",
    "ZAR": "R",
    "NGN": "₦",
}


def tenant_default_settings(tenant) -> dict[str, str]:
    """Baseline workspace settings written when a tenant is provisioned."""
    symbol = CURRENCY_SYMBOLS.get((tenant.currency or "").upper(), tenant.currency or "KSh")
    return {
        "company_name": tenant.company_name,
        "company_email": tenant.admin_email,
        "company_phone": tenant.phone_number or "",
        "currency_symbol": symbol,
        "currency_code": tenant.currency or "KES",
    }


def provision_company_settings(tenant) -> None:
    from apps.core.models import CompanySetting

    values = tenant_default_settings(tenant)
    for key, value in values.items():
        CompanySetting.objects.update_or_create(
            tenant=tenant,
            setting_key=key,
            defaults={"setting_value": value},
        )


def provision_rbac_catalog() -> dict[tuple[str, str], object]:
    """Ensure the global permission reference catalogue exists."""
    from apps.core.models import Permission

    permissions = {}
    for module in RBAC_MODULES:
        for action in RBAC_ACTIONS:
            permission, _ = Permission.objects.get_or_create(
                module=module,
                action=action,
                defaults={
                    "name": f"{action.title()} {module}",
                    "description": f"Allows {action} on {module}",
                },
            )
            permissions[(module, action)] = permission
    return permissions


@transaction.atomic
def provision_tenant_rbac(tenant) -> dict[str, object]:
    """Create the default role catalogue inside one workspace, idempotently."""
    from apps.core.models import Role, RolePermission

    permissions = provision_rbac_catalog()
    now = timezone.now()
    roles = {}
    with tenant_context(tenant):
        for name, (display_name, description) in RBAC_ROLE_DEFINITIONS.items():
            role, _ = Role.objects.get_or_create(
                name=name,
                defaults={
                    "display_name": display_name,
                    "description": description,
                    "created_at": now,
                    "updated_at": now,
                },
            )
            roles[name] = role
        for role_name, module_actions in RBAC_ROLE_PERMISSIONS.items():
            role = roles[role_name]
            for module, actions in module_actions.items():
                for action in actions:
                    RolePermission.objects.get_or_create(
                        role_id=role.id,
                        permission_id=permissions[(module, action)].id,
                    )
    return roles


def get_currency_symbol(settings: dict | None = None) -> str:
    settings = settings if settings is not None else get_company_settings()
    return settings.get("currency_symbol") or settings.get("currency_code") or "KSh"


def document_defaults(settings: dict | None = None) -> dict:
    """Editable defaults for quotes, invoices and purchasing documents."""
    values = settings if settings is not None else get_company_settings()

    def whole_days(key: str, default: int) -> int:
        try:
            return max(0, min(int(str(values.get(key, default)).strip()), 3650))
        except (TypeError, ValueError):
            return default

    due_days = whole_days("invoice_due_days", 30)
    valid_days = whole_days("quote_valid_days", 30)
    tax_rate = to_decimal(values.get("vat_rate") or values.get("tax_rate") or "0")
    if tax_rate < 0:
        tax_rate = Decimal("0")
    return {
        "invoice_due_days": due_days,
        "quote_valid_days": valid_days,
        "tax_rate": tax_rate,
        "payment_terms": f"Net {due_days}",
    }


def to_decimal(value, default: str = "0") -> Decimal:
    try:
        return Decimal(str(value).replace(",", "").strip() or default)
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(default)


def parse_date(value, default=None):
    if not value:
        return default
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return default


def _sequence_scope() -> str:
    tenant = current_tenant()
    if tenant is None or tenant is ALL_TENANTS:
        return "global"
    return f"tenant:{tenant.pk}"


def _increment_counter(scope: str, key: str, seed_query) -> int:
    """Atomically increment a document counter, seeding it from existing rows."""
    now = timezone.now()
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE document_sequences SET value = value + 1, updated_at = %s "
            "WHERE scope = %s AND sequence_key = %s RETURNING value",
            [now, scope, key],
        )
        row = cursor.fetchone()
        if row is not None:
            return int(row[0])
        seed = max(1, int(seed_query(cursor) or 1))
        cursor.execute(
            "INSERT INTO document_sequences (scope, sequence_key, value, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s) "
            "ON CONFLICT (scope, sequence_key) "
            "DO UPDATE SET value = document_sequences.value + 1, updated_at = %s "
            "RETURNING value",
            [scope, key, seed, now, now, now],
        )
        row = cursor.fetchone()
    return int(row[0])


def next_number(key: str) -> int:
    """Allocate a concurrency-safe integer from a named workspace counter."""
    return _increment_counter(_sequence_scope(), f"number:{key}", lambda cursor: 1)


def _tenant_clause(tenant) -> tuple[str, list[object]]:
    if tenant is None or tenant is ALL_TENANTS:
        return "", []
    return " AND tenant_id = %s", [tenant.pk]


def next_sequence(prefix: str, table: str, column: str) -> str:
    """Generate a document number like QUO-20261023-0007.

    Numbering uses an atomic counter row so concurrent checkouts cannot
    allocate the same number. The counter is seeded from the newest existing
    document the first time a prefix is used.
    """
    today = timezone.localdate()
    scope = _sequence_scope()
    key = f"sequence:{table}:{column}:{prefix}:{today:%Y%m%d}"
    tenant = current_tenant()
    like = f"{prefix}-{today:%Y%m%d}-%"

    def seed(cursor):
        clause, params = _tenant_clause(tenant)
        cursor.execute(
            f"SELECT {column} FROM {table} WHERE {column} LIKE %s{clause} "
            f"ORDER BY LENGTH({column}) DESC, {column} DESC LIMIT 1",
            [like, *params],
        )
        row = cursor.fetchone()
        if not row or not row[0]:
            return 1
        try:
            return int(str(row[0]).rsplit("-", 1)[-1]) + 1
        except (ValueError, IndexError):
            return 1

    number = _increment_counter(scope, key, seed)
    return f"{prefix}-{today:%Y%m%d}-{number:04d}"


def next_code(prefix: str, table: str, column: str, width: int = 4) -> str:
    """Generate a sequential code like CLI-0007 (no date component)."""
    scope = _sequence_scope()
    tenant = current_tenant()

    def seed(cursor):
        clause, params = _tenant_clause(tenant)
        cursor.execute(
            f"SELECT {column} FROM {table} WHERE {column} LIKE %s{clause}",
            [f"{prefix}-%", *params],
        )
        highest = 0
        for (value,) in cursor.fetchall():
            suffix = str(value or "").rpartition("-")[2]
            if suffix.isdigit():
                highest = max(highest, int(suffix))
        return highest + 1

    number = _increment_counter(
        scope, f"code:{table}:{column}:{prefix}", seed
    )
    return f"{prefix}-{number:0{width}d}"


def daterange(start, end):
    for offset in range((end - start).days + 1):
        yield start + timedelta(days=offset)
