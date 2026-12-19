from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.core.models import User
from apps.saas.models import (
    SaasModule,
    Tenant,
    TenantLicense,
    TenantMembership,
    TenantModule,
)
from apps.saas.services import (
    activate_tenant_license_file,
    issue_tenant_license,
    tenant_license_active,
    tenant_can_access_path,
)


class TenantLicenseActivationTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(
            company_name="Licensed Company",
            slug="licensed-company",
            admin_email="licensed@example.com",
            status="trial",
        )
        self.user = User.objects.create_user(
            email="licensed@example.com",
            username="licensed",
            password="Test-Password-2026!",
            role="admin",
            status="active",
        )
        TenantMembership.objects.create(
            tenant=self.tenant,
            user=self.user,
            role="owner",
            status="active",
        )
        self.module, _ = SaasModule.objects.get_or_create(
            code="SORA_INVENTORY",
            defaults={
                "name": "Inventory",
                "is_available": True,
            },
        )

    def test_issue_and_activate_signed_license(self):
        issued = issue_tenant_license(
            self.tenant,
            organization_email="licensed@example.com",
            module_codes=["SORA_INVENTORY"],
            max_users=10,
            actor=self.user,
        )
        license_row = issued["license"]
        self.assertTrue(tenant_license_active(self.tenant))

        license_row.status = "pending"
        license_row.tenant = None
        license_row.save(update_fields=["status", "tenant", "updated_at"])

        import json

        document = SimpleUploadedFile(
            "license.json",
            json.dumps(issued["file"]).encode("utf-8"),
            content_type="application/json",
        )
        activated = activate_tenant_license_file(
            document=document,
            tenant=self.tenant,
            user=self.user,
        )
        self.assertEqual(activated.status, "active")
        self.assertEqual(activated.module_codes, ["SORA_INVENTORY"])

    def test_tampered_license_signature_is_rejected(self):
        issued = issue_tenant_license(
            self.tenant,
            organization_email="licensed@example.com",
            module_codes=["SORA_INVENTORY"],
        )
        import json

        document = SimpleUploadedFile(
            "license.json",
            json.dumps({
                "format": "velldot-license",
                "payload": issued["file"]["payload"],
                "signature": "0" * 64,
            }).encode("utf-8"),
            content_type="application/json",
        )
        with self.assertRaises(ValueError):
            activate_tenant_license_file(document=document, tenant=self.tenant)

    def test_public_signup_does_not_issue_modules(self):
        from apps.saas.services import provision_tenant

        result = provision_tenant(
            company_name="Unlicensed Signup",
            admin_email="unlicensed@example.com",
            password="Test-Password-2026!",
            module_codes=[],
            is_demo=False,
        )
        self.assertEqual(result["modules"], [])

    def test_trial_tenant_can_access_selected_trial_module(self):
        from apps.saas.models import TenantModule

        TenantModule.objects.create(
            tenant=self.tenant,
            module=self.module,
            is_enabled=True,
            source="trial",
        )
        self.assertTrue(
            tenant_can_access_path(self.tenant, "/inventory/dashboard")
        )
