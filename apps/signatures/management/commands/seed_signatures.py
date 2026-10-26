"""Prepare the signatures workspace and optionally create demo cards.

The command is safe to run repeatedly after a deployment. It registers the
SORA_SIGNATURES catalogue entry, licenses the demo workspace, creates the
editable starter templates and wallet designs, and (with ``--demo``) publishes
a few employee cards from the existing HR records.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.core.models import Employee, User
from apps.core.tenancy import default_tenant, tenant_context
from apps.saas.models import SaasModule, TenantModule
from apps.saas.services import seed_reference_data
from apps.signatures.models import EmployeeSignature, SignatureBanner, SignatureTemplate
from apps.signatures.services import ensure_starter_content, queue_sync

DEMO_LIMIT = 6


class Command(BaseCommand):
    help = "License Velldot Signatures for the demo workspace and seed editable starter content."

    def add_arguments(self, parser):
        parser.add_argument(
            "--demo",
            action="store_true",
            help="Publish digital cards for up to six active employees who have a work email.",
        )
        parser.add_argument(
            "--tenant",
            default="",
            help="Workspace slug to license. Defaults to the primary workspace.",
        )

    def handle(self, *args, **options):
        seed_reference_data()
        module = SaasModule.objects.filter(code="SORA_SIGNATURES").first()
        if module is None:
            raise CommandError("The SORA_SIGNATURES catalogue entry could not be created.")
        if not module.is_available:
            module.is_available = True
            module.save(update_fields=["is_available"])

        if options.get("tenant"):
            from apps.saas.models import Tenant

            tenant = Tenant.objects.filter(slug=options["tenant"]).first()
        else:
            tenant = default_tenant()
        if tenant is None:
            raise CommandError("No workspace exists. Apply migrations before seeding.")

        TenantModule.objects.get_or_create(
            tenant=tenant,
            module=module,
            defaults={"is_enabled": True, "source": "manual", "note": "Signatures seed"},
        )

        with tenant_context(tenant):
            with transaction.atomic():
                ensure_starter_content()
                if options.get("demo"):
                    self._demo(tenant)

        self.stdout.write(
            self.style.SUCCESS(
                f"Velldot Signatures is ready for {tenant.company_name}."
                + (" Demo cards were published." if options.get("demo") else "")
            )
        )

    def _demo(self, tenant) -> None:
        admin = User.objects.filter(email="admin@sora.com").first()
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
                "created_by": admin.id if admin else None,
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
                created_by=admin.id if admin else None,
            )
            queue_sync(
                assignment,
                trigger="manual",
                reason="Demo signature published",
                actor_id=admin.id if admin else None,
            )
            created += 1
        self.stdout.write(f"{created} demo card(s) published.")
