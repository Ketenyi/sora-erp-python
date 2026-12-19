from django.test import TestCase

from apps.core.models import User
from apps.saas.models import SaasModule, Tenant, TenantMembership, TenantModule


class SettingsIndexTests(TestCase):
    def test_empty_company_settings_render_with_vat_fallback(self):
        tenant = Tenant.objects.create(
            company_name="Empty Settings",
            slug="empty-settings",
            admin_email="empty-settings@example.com",
        )
        user = User.objects.create_user(
            email="empty-settings@example.com",
            username="empty-settings",
            password="Test-Password-2026!",
            role="admin",
            status="active",
        )
        TenantMembership.objects.create(
            tenant=tenant,
            user=user,
            role="owner",
            status="active",
        )
        module = SaasModule.objects.get(code="SORA_SALES_CRM")
        TenantModule.objects.create(
            tenant=tenant,
            module=module,
            is_enabled=True,
            source="trial",
        )
        self.client.force_login(user)
        response = self.client.get(
            "/settings/",
            HTTP_HOST="localhost",
            secure=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "16")

    def test_platform_admin_can_configure_mail_identity_without_tenant_modules(self):
        tenant = Tenant.objects.create(
            company_name="Platform Admin Settings",
            slug="platform-admin-settings",
            admin_email="platform-admin@example.com",
        )
        user = User.objects.create_user(
            email="platform-admin@example.com",
            username="platform-admin",
            password="Test-Password-2026!",
            role="super_admin",
            status="active",
            is_platform_admin=True,
        )
        TenantMembership.objects.create(
            tenant=tenant,
            user=user,
            role="owner",
            status="active",
        )
        self.client.force_login(user)
        response = self.client.get(
            "/settings/email-identities/create",
            HTTP_HOST="localhost",
            secure=True,
        )
        self.assertEqual(response.status_code, 200)
