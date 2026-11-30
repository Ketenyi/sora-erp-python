"""Create the first workspace and owner without demo data or implicit privileges."""

from __future__ import annotations

import os
from datetime import timedelta

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_slug
from django.db import transaction
from django.utils import timezone

from apps.core.models import User
from apps.saas.models import Tenant, TenantAuditLog, TenantMembership, TenantModule
from apps.saas.services import available_modules, seed_reference_data


class Command(BaseCommand):
    help = "Create an explicit workspace and its first owner administrator."

    def add_arguments(self, parser):
        parser.add_argument("--company-name", required=True)
        parser.add_argument("--slug", required=True)
        parser.add_argument("--email", required=True)
        parser.add_argument(
            "--password-env",
            required=True,
            help="Name of the environment variable containing the owner password.",
        )
        parser.add_argument(
            "--module",
            action="append",
            default=[],
            dest="modules",
            help="Module code to license; repeat for multiple modules. No modules are granted by default.",
        )
        parser.add_argument(
            "--platform-admin",
            action="store_true",
            help="Also grant cross-workspace platform administration (explicit opt-in).",
        )
        parser.add_argument(
            "--demo-workspace",
            action="store_true",
            help="Mark the workspace as isolated demo data eligible for demo seeders.",
        )
        parser.add_argument("--trial-days", type=int, default=30)

    @transaction.atomic
    def handle(self, *args, **options):
        company_name = (options["company_name"] or "").strip()
        slug = (options["slug"] or "").strip().lower()
        email = (options["email"] or "").strip().lower()
        trial_days = options["trial_days"]
        if not company_name:
            raise CommandError("Company name is required.")
        try:
            validate_slug(slug)
        except ValidationError as exc:
            raise CommandError("Slug must contain only letters, numbers, underscores or hyphens.") from exc
        if trial_days <= 0:
            raise CommandError("Trial days must be positive.")
        if Tenant.objects.filter(slug=slug).exists():
            raise CommandError("A workspace with that slug already exists.")
        if User.objects.filter(email__iexact=email).exists():
            raise CommandError("A user with that email already exists.")

        password_env = options["password_env"]
        password = os.getenv(password_env, "")
        if not password:
            raise CommandError(
                f"The environment variable {password_env!r} is missing or empty."
            )
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError("The owner password does not meet the password policy: " + "; ".join(exc.messages))

        module_codes = list(dict.fromkeys(options["modules"]))
        seed_reference_data()
        catalogue = {module.code: module for module in available_modules()}
        unknown = sorted(set(module_codes) - set(catalogue))
        if unknown:
            raise CommandError("Unknown or unavailable module code(s): " + ", ".join(unknown))

        now = timezone.now()
        tenant = Tenant.objects.create(
            company_name=company_name,
            slug=slug,
            admin_email=email,
            brand_name=company_name,
            status="trial",
            trial_starts_at=now,
            trial_ends_at=now + timedelta(days=trial_days),
            is_demo=bool(options["demo_workspace"]),
        )
        username = self._unique_username(email)
        user = User.objects.create_user(
            email=email,
            password=password,
            username=username,
            first_name="",
            last_name="",
            role="admin",
            status="active",
            is_platform_admin=bool(options["platform_admin"]),
        )
        TenantMembership.objects.create(
            tenant=tenant,
            user=user,
            role="owner",
            status="active",
        )
        for code in module_codes:
            TenantModule.objects.create(
                tenant=tenant,
                module=catalogue[code],
                is_enabled=True,
                source="manual",
                note="Explicit initial workspace bootstrap",
                granted_by=user,
            )
        TenantAuditLog.objects.create(
            tenant=tenant,
            actor=user,
            action="workspace.bootstrapped",
            details=(
                f"Workspace and owner created explicitly with {len(module_codes)} module(s). "
                f"Platform administration: {'granted' if user.is_platform_admin else 'not granted'}."
            ),
        )
        tenant._enabled_modules = None
        self.stdout.write(
            self.style.SUCCESS(
                f"Created workspace {tenant.slug} with owner {user.email} and "
                f"{len(module_codes)} licensed module(s)."
            )
        )

    @staticmethod
    def _unique_username(email: str) -> str:
        base = (email.split("@")[0] or "owner")[:80]
        candidate = base
        counter = 2
        while User.objects.filter(username=candidate).exists():
            candidate = f"{base}{counter}"
            counter += 1
        return candidate
