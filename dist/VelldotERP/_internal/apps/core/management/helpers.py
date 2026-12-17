"""Shared safety helpers for explicit workspace management commands."""

from __future__ import annotations

import os

from django.conf import settings
from django.core.management.base import CommandError

from apps.core.models import User
from apps.saas.models import Tenant

DEMO_DATA_OVERRIDE_ENV = "VELLDOT_ALLOW_DEMO_DATA"


def add_tenant_argument(parser) -> None:
    parser.add_argument(
        "--tenant",
        required=True,
        help="Slug of the workspace to modify.",
    )


def resolve_tenant(slug: str) -> Tenant:
    try:
        return Tenant.objects.get(slug=slug)
    except Tenant.DoesNotExist as exc:
        raise CommandError("No workspace exists with that slug.") from exc


def require_demo_workspace(tenant: Tenant) -> None:
    """Require an isolated demo workspace before creating sample business data."""
    override = os.getenv(DEMO_DATA_OVERRIDE_ENV) == "1"
    if not tenant.is_demo and not override:
        raise CommandError(
            "Refusing to seed demo data into a non-demo workspace. Select a demo "
            f"workspace or set {DEMO_DATA_OVERRIDE_ENV}=1 for isolated staging."
        )
    if not settings.DEBUG and not override:
        raise CommandError(
            "Demo seeding is disabled outside DEBUG. For an isolated staging "
            f"workspace only, set {DEMO_DATA_OVERRIDE_ENV}=1 and retry."
        )


def active_workspace_admin(tenant: Tenant) -> User | None:
    return (
        User.objects.filter(
            tenant_memberships__tenant=tenant,
            tenant_memberships__status="active",
            tenant_memberships__role__in=["owner", "admin"],
        )
        .order_by("id")
        .first()
    )
