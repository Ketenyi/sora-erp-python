"""Prepare the signatures workspace and optionally create demo cards.

The command is safe to run repeatedly after a deployment. It requires an
available SORA_SIGNATURES catalogue entry, licenses the selected workspace,
creates editable starter templates and wallet designs, and (with ``--demo``)
publishes a few employee cards from the existing HR records.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.core.management.helpers import (
    active_workspace_admin,
    add_tenant_argument,
    require_demo_workspace,
    resolve_tenant,
)
from apps.core.models import Employee
from apps.core.tenancy import tenant_context
from apps.saas.models import SaasModule, TenantModule
from apps.signatures.models import EmployeeSignature, SignatureBanner, SignatureTemplate
from apps.signatures.services import ensure_starter_content, queue_sync

DEMO_LIMIT = 6


class Command(BaseCommand):
    help = "License Velldot Signatures for the selected workspace and seed editable starter content."

    def add_arguments(self, parser):
        add_tenant_argument(parser)
        parser.add_argument(
            "--demo",
            action="store_true",
            help="Publish digital cards for up to six active employees who have a work email.",
        )

    def handle(self, *args, **options):
        tenant = resolve_tenant(options["tenant"])
        demo = options.get("demo", False)
        if demo:
            require_demo_workspace(tenant)
        module = SaasModule.objects.filter(code="SORA_SIGNATURES").first()
        if module is None:
            raise CommandError("The SORA_SIGNATURES catalogue entry is missing.")
        if not module.is_available:
            raise CommandError("The SORA_SIGNATURES catalogue entry is unavailable.")

        admin = None
        if demo:
            admin = active_workspace_admin(tenant)
            if admin is None:
                raise CommandError("The selected workspace has no active owner or admin.")

        TenantModule.objects.get_or_create(
            tenant=tenant,
            module=module,
            defaults={"is_enabled": True, "source": "manual", "note": "Signatures seed"},
        )

        with tenant_context(tenant):
            with transaction.atomic():
                ensure_starter_content()
                if demo:
                    self._demo(tenant, admin)

        self.stdout.write(
            self.style.SUCCESS(
                f"Velldot Signatures is ready for {tenant.company_name}."
                + (" Demo cards were published." if demo else "")
            )
        )

    def _demo(self, tenant, admin) -> None:
        template = (
            SignatureTemplate.objects.filter(status="active", is_default=True).first()
            or SignatureTemplate.objects.filter(status="active").first()
        )
        banner, _ = SignatureBanner.objects.get_or_create(
            name="Digital card campaign",
            defaults={
                "campaign": "Always-on",
                "alt_text": "Open my digital business card",
                "status": "active",
                "weight": 10,
                "created_by": admin.id,
            },
        )
        candidates = (
            Employee.objects.filter(status="active", email__isnull=False)
            .exclude(email="")
            .exclude(employment_status__in=["terminated", "resigned", "retired"])
            .exclude(signatures__isnull=False)
            .order_by("first_name", "last_name")[:DEMO_LIMIT]
        )
        created = 0
        for employee in candidates:
            assignment = EmployeeSignature.objects.create(
                employee=employee,
                template=template,
                banner=banner,
                display_name=f"{employee.first_name} {employee.last_name}".strip(),
                job_title=employee.job_title or "",
                email=employee.email,
                phone=employee.phone or "",
                tagline=f"{employee.job_title or 'Team member'} at {tenant.company_name}.",
                card_headline="Let's connect.",
                card_bio="Reach me directly with the details on this card.",
                signature_status="active",
                public_enabled=True,
                created_by=admin.id,
            )
            queue_sync(
                assignment,
                trigger="manual",
                reason="Demo signature published",
                actor_id=admin.id,
            )
            created += 1
        self.stdout.write(f"{created} demo card(s) published.")
