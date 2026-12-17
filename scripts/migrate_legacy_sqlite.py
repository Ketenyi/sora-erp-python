"""Migrate a recovered legacy SQLite workspace into PostgreSQL safely."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.apps import apps
from django.db import connections
from django.db.models import ForeignKey, OneToOneField

from apps.core.models import User
from apps.core.tenancy import tenant_context
from apps.saas.models import (
    Tenant,
    TenantAuditLog,
    TenantDomain,
    TenantMembership,
    TenantModule,
)


def add_legacy_connection(source_path: Path) -> None:
    source = source_path.resolve()
    settings_alias = {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(source),
        "ATOMIC_REQUESTS": False,
        "AUTOCOMMIT": True,
        "CONN_MAX_AGE": 0,
        "CONN_HEALTH_CHECKS": False,
        "OPTIONS": {},
        "TIME_ZONE": None,
        "TEST": {
            "CHARSET": None,
            "COLLATION": None,
            "MIGRATE": True,
            "MIRROR": None,
            "NAME": None,
        },
    }
    connections.databases["legacy"] = settings_alias


def source_tenant():
    return Tenant.objects.using("legacy").exclude(slug="").order_by("id").first()


def copy_user(source_user, target_tenant) -> User:
    defaults = {
        "username": source_user.username,
        "first_name": source_user.first_name,
        "last_name": source_user.last_name,
        "password": source_user.password,
        "role": source_user.role,
        "employee_id": source_user.employee_id,
        "role_id": source_user.role_id,
        "is_platform_admin": source_user.is_platform_admin,
        "status": source_user.status,
    }
    target = User.objects.filter(email__iexact=source_user.email).first()
    if target is None:
        target = User(
            email=source_user.email,
            **defaults,
        )
        target.save(using="default")
    else:
        if target.email.lower() == "admin@sora.com":
            target.role = "super_admin"
            target.status = "active"
            target.is_platform_admin = True
            target.save(
                using="default",
                update_fields=[
                    "role",
                    "status",
                    "is_platform_admin",
                    "updated_at",
                ],
            )
            membership = TenantMembership.objects.using("default").filter(
                tenant=target_tenant, user=target
            ).first()
            if membership is None:
                TenantMembership.objects.using("default").create(
                    tenant=target_tenant,
                    user=target,
                    role="owner",
                    status="active",
                )
            return target
        for field, value in defaults.items():
            setattr(target, field, value)
        if target.email.lower() == "admin@sora.com":
            target.role = "super_admin"
            target.status = "active"
            target.is_platform_admin = True
            target.save(
                using="default",
                update_fields=[
                    "username",
                    "first_name",
                    "last_name",
                    "password",
                    "role",
                    "employee_id",
                    "role_id",
                    "is_platform_admin",
                    "status",
                    "updated_at",
                ],
            )
        else:
            target.save(using="default")

    membership = TenantMembership.objects.using("default").filter(
        tenant=target_tenant, user=target
    ).first()
    if membership is None:
        role = "owner" if target.email.lower() == "admin@sora.com" else "member"
        TenantMembership.objects.using("default").create(
            tenant=target_tenant,
            user=target,
            role=role,
            status="active",
        )
    return target


def copy_model_rows(model, source_tenant, target_tenant, user_map) -> int:
    tenant_field = next(
        (field for field in model._meta.concrete_fields if field.name == "tenant"),
        None,
    )
    if tenant_field is None:
        return 0

    source_rows = list(
        model._base_manager.using("legacy").filter(tenant_id=source_tenant.pk)
    )
    copied = 0
    with tenant_context(target_tenant):
        for source_row in source_rows:
            field_values = {}
            for field in model._meta.concrete_fields:
                if field.primary_key:
                    continue
                attname = field.attname
                value = getattr(source_row, attname)

                if field.name == "tenant":
                    field_values[attname] = target_tenant.pk
                elif isinstance(field, (ForeignKey, OneToOneField)) and field.remote_field.model is User:
                    field_values[attname] = user_map.get(value)
                else:
                    field_values[attname] = value

            pk = getattr(source_row, model._meta.pk.attname)
            target_row = model._base_manager.using("default").filter(pk=pk).first()
            if target_row is not None:
                continue
            field_values[model._meta.pk.attname] = pk
            try:
                model._base_manager.using("default").create(**field_values)
            except Exception as exc:
                print(
                    f"SKIP {model._meta.label_lower} pk={pk}: {type(exc).__name__}: {exc}",
                    file=sys.stderr,
                )
        copied = len(source_rows)
    return copied


def reset_sequences() -> None:
    with connections["default"].cursor() as cursor:
        for model in apps.get_models():
            if not model._meta.managed or model._meta.pk is None:
                continue
            pk = model._meta.pk
            if pk.get_internal_type() not in {
                "AutoField",
                "BigAutoField",
                "SmallAutoField",
            }:
                continue
            table = model._meta.db_table
            pk_column = pk.column
            if not table.replace("_", "").isalnum():
                continue
            cursor.execute(
                f"""
                SELECT setval(
                    pg_get_serial_sequence(%s, %s),
                    COALESCE((SELECT MAX("{pk_column}") FROM "{table}"), 1),
                    (SELECT MAX("{pk_column}") IS NOT NULL FROM "{table}")
                )
                """,
                [table, pk_column],
            )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    add_legacy_connection(args.source)
    with connections["legacy"].cursor():
        pass

    legacy_tenant = source_tenant()
    if legacy_tenant is None:
        print("SOURCE: no legacy Tenant found")
        return 2

    source_users = list(User.objects.using("legacy").filter(status="active").order_by("id"))
    scoped_models = []
    for model in apps.get_models():
        if any(field.name == "tenant" for field in model._meta.concrete_fields):
            scoped_models.append(model)

    print(f"SOURCE tenant: {legacy_tenant.slug} ({legacy_tenant.company_name})")
    print(f"SOURCE users: {len(source_users)}")
    print(f"SOURCE tenant-scoped models: {len(scoped_models)}")

    if not args.apply:
        for model in scoped_models:
            count = model._base_manager.using("legacy").filter(
                tenant_id=legacy_tenant.pk
            ).count()
            if count:
                print(f"DRY-RUN {model._meta.label_lower}: {count}")
        print("DRY-RUN only; pass --apply to migrate")
        return 0

    target_tenant, created = Tenant.objects.using("default").get_or_create(
        slug=legacy_tenant.slug,
        defaults={
            "company_name": legacy_tenant.company_name,
            "brand_name": legacy_tenant.brand_name,
            "admin_email": legacy_tenant.admin_email,
            "phone_number": legacy_tenant.phone_number,
            "currency": legacy_tenant.currency,
            "timezone_name": legacy_tenant.timezone_name,
            "status": legacy_tenant.status,
            "trial_starts_at": legacy_tenant.trial_starts_at,
            "trial_ends_at": legacy_tenant.trial_ends_at,
            "subscription_starts_at": legacy_tenant.subscription_starts_at,
            "subscription_ends_at": legacy_tenant.subscription_ends_at,
            "primary_color": legacy_tenant.primary_color,
            "logo_url": legacy_tenant.logo_url,
        },
    )
    if not created:
        target_tenant.company_name = legacy_tenant.company_name
        target_tenant.brand_name = legacy_tenant.brand_name
        target_tenant.admin_email = legacy_tenant.admin_email
        target_tenant.phone_number = legacy_tenant.phone_number
        target_tenant.currency = legacy_tenant.currency
        target_tenant.timezone_name = legacy_tenant.timezone_name
        target_tenant.primary_color = legacy_tenant.primary_color
        target_tenant.logo_url = legacy_tenant.logo_url
        target_tenant.save(
            using="default",
            update_fields=[
                "company_name", "brand_name", "admin_email", "phone_number",
                "currency", "timezone_name", "primary_color", "logo_url",
            ],
        )

    user_map: dict[int, int] = {}
    for source_user in source_users:
        target_user = copy_user(source_user, target_tenant)
        user_map[source_user.pk] = target_user.pk

    for model in scoped_models:
        if model in (Tenant, TenantMembership, TenantModule, TenantDomain,
                     ):
            continue
        count = copy_model_rows(model, legacy_tenant, target_tenant, user_map)
        if count:
            print(f"COPIED {model._meta.label_lower}: {count}")

    for source_domain in TenantDomain.objects.using("legacy").filter(
        tenant_id=legacy_tenant.pk
    ):
        TenantDomain.objects.using("default").get_or_create(
            hostname=source_domain.hostname,
            defaults={
                "tenant": target_tenant,
                "status": source_domain.status,
                "is_primary": source_domain.is_primary,
                "verification_token": source_domain.verification_token,
                "verified_at": source_domain.verified_at,
            },
        )

    for source_module in TenantModule.objects.using("legacy").filter(
        tenant_id=legacy_tenant.pk
    ):
        module_code = source_module.module.code
        target_module = apps.get_model("saas", "SaasModule").objects.using(
            "default"
        ).filter(code=module_code).first()
        if target_module:
            TenantModule.objects.using("default").get_or_create(
                tenant=target_tenant,
                module=target_module,
                defaults={
                    "is_enabled": source_module.is_enabled,
                    "source": source_module.source,
                    "enabled_at": source_module.enabled_at,
                    "disabled_at": source_module.disabled_at,
                    "valid_until": source_module.valid_until,
                    "note": source_module.note,
                },
            )

    reset_sequences()
    print(f"MIGRATED {legacy_tenant.slug} -> PostgreSQL tenant {target_tenant.slug}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
