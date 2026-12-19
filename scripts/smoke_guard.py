"""Explicit safety gate for destructive demo smoke checks."""

from __future__ import annotations

import os
import secrets


def _required_value(name: str, *, strip: bool = False) -> str:
    value = os.environ.get(name)
    if value is None or not value.strip():
        raise RuntimeError(f"Smoke check refused: {name} must be set to a non-empty value.")
    return value.strip() if strip else value


def require_smoke_context():
    """Return the explicitly selected demo tenant and admin credentials.

    Call this immediately after ``django.setup()`` and before any other ORM or
    test-client action. Password values are never included in errors.
    """
    from django.apps import apps

    if not apps.ready:
        raise RuntimeError(
            "Smoke check refused: require_smoke_context() must be called after django.setup()."
        )

    required = (
        "VELLDOT_ALLOW_SMOKE",
        "VELLDOT_SMOKE_TENANT",
        "VELLDOT_SMOKE_EMAIL",
        "VELLDOT_SMOKE_PASSWORD",
    )
    missing = [name for name in required if not os.environ.get(name, "").strip()]
    if missing:
        raise RuntimeError(
            "Smoke check refused; missing required environment variable(s): "
            + ", ".join(missing)
        )

    if os.environ["VELLDOT_ALLOW_SMOKE"] != "1":
        raise RuntimeError(
            "Smoke check refused: VELLDOT_ALLOW_SMOKE must be exactly 1 to allow "
            "destructive demo checks."
        )

    from apps.saas.models import Tenant

    slug = _required_value("VELLDOT_SMOKE_TENANT", strip=True)
    try:
        tenant = Tenant.objects.get(slug=slug)
    except Tenant.DoesNotExist as exc:
        raise RuntimeError(f"Smoke check refused: no tenant exists with slug {slug!r}.") from exc

    if not tenant.is_demo:
        raise RuntimeError(
            f"Smoke check refused: tenant {slug!r} is not marked as a demo tenant."
        )

    email = _required_value("VELLDOT_SMOKE_EMAIL", strip=True)
    password = _required_value("VELLDOT_SMOKE_PASSWORD")
    return tenant, email, password


def runtime_password() -> str:
    """Generate a password for an account created by a smoke check."""
    return secrets.token_urlsafe(18)


def secondary_credential(role: str) -> tuple[str, str]:
    """Return environment-backed credentials for an existing secondary user."""
    normalized_role = role.strip().upper()
    if not normalized_role or not all(part.isalnum() for part in normalized_role.split("_")):
        raise RuntimeError("Smoke check refused: secondary credential role must be a role name.")

    email_name = f"VELLDOT_SMOKE_{normalized_role}_EMAIL"
    password_name = f"VELLDOT_SMOKE_{normalized_role}_PASSWORD"
    missing = [name for name in (email_name, password_name) if not os.environ.get(name, "").strip()]
    if missing:
        raise RuntimeError(
            f"Smoke check refused: secondary role {normalized_role!r} requires "
            + ", ".join(missing)
            + "."
        )

    email = _required_value(email_name, strip=True)
    password = _required_value(password_name)
    return email, password
