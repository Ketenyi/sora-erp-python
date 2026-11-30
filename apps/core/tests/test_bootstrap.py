import io
import os
import secrets
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.core.management.helpers import require_demo_workspace
from apps.core.models import User
from apps.saas.models import SaasPlan, Tenant, TenantMembership, TenantModule
from apps.saas.services import provision_tenant


class ExplicitBootstrapTests(TestCase):
    def test_bootstrap_creates_owner_without_implicit_platform_or_module_access(self):
        password = secrets.token_urlsafe(24)
        output = io.StringIO()
        with patch.dict(os.environ, {"VELLDOT_TEST_BOOTSTRAP_PASSWORD": password}):
            call_command(
                "bootstrap_admin",
                company_name="Bootstrap Workspace",
                slug="bootstrap-workspace",
                email="owner@example.com",
                password_env="VELLDOT_TEST_BOOTSTRAP_PASSWORD",
                stdout=output,
            )

        tenant = Tenant.objects.get(slug="bootstrap-workspace")
        user = User.objects.get(email="owner@example.com")
        membership = TenantMembership.objects.get(tenant=tenant, user=user)
        self.assertEqual(membership.role, "owner")
        self.assertEqual(membership.status, "active")
        self.assertFalse(user.is_platform_admin)
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password(password))
        self.assertFalse(TenantModule.objects.filter(tenant=tenant).exists())
        self.assertNotIn(password, output.getvalue())

    def test_bootstrap_grants_only_explicitly_requested_modules(self):
        password = secrets.token_urlsafe(24)
        with patch.dict(os.environ, {"VELLDOT_TEST_BOOTSTRAP_PASSWORD": password}):
            call_command(
                "bootstrap_admin",
                company_name="Licensed Workspace",
                slug="licensed-workspace",
                email="licensed-owner@example.com",
                password_env="VELLDOT_TEST_BOOTSTRAP_PASSWORD",
                module=["SORA_SALES_CRM"],
                platform_admin=True,
                demo_workspace=True,
                stdout=io.StringIO(),
            )

        tenant = Tenant.objects.get(slug="licensed-workspace")
        user = User.objects.get(email="licensed-owner@example.com")
        self.assertTrue(tenant.is_demo)
        self.assertTrue(user.is_platform_admin)
        self.assertEqual(
            list(
                TenantModule.objects.filter(tenant=tenant, is_enabled=True).values_list(
                    "module__code", flat=True
                )
            ),
            ["SORA_SALES_CRM"],
        )

    def test_invalid_bootstrap_module_rolls_back_workspace_and_user(self):
        password = secrets.token_urlsafe(24)
        with patch.dict(os.environ, {"VELLDOT_TEST_BOOTSTRAP_PASSWORD": password}):
            with self.assertRaises(CommandError):
                call_command(
                    "bootstrap_admin",
                    company_name="Invalid Workspace",
                    slug="invalid-workspace",
                    email="invalid-owner@example.com",
                    password_env="VELLDOT_TEST_BOOTSTRAP_PASSWORD",
                    module=["NOT_A_REAL_MODULE"],
                    stdout=io.StringIO(),
                )
        self.assertFalse(Tenant.objects.filter(slug="invalid-workspace").exists())
        self.assertFalse(User.objects.filter(email="invalid-owner@example.com").exists())


class FailClosedProvisioningTests(TestCase):
    def test_explicit_empty_module_selection_grants_nothing(self):
        result = provision_tenant(
            company_name="No Modules",
            admin_email="no-modules@example.com",
            password=secrets.token_urlsafe(24),
            module_codes=[],
        )
        self.assertFalse(TenantModule.objects.filter(tenant=result["tenant"]).exists())

    def test_unknown_module_selection_rolls_back_provisioning(self):
        with self.assertRaises(ValueError):
            provision_tenant(
                company_name="Invalid Modules",
                admin_email="invalid-modules@example.com",
                password=secrets.token_urlsafe(24),
                module_codes=["NOT_A_REAL_MODULE"],
            )
        self.assertFalse(Tenant.objects.filter(slug="invalid-modules").exists())
        self.assertFalse(User.objects.filter(email="invalid-modules@example.com").exists())

    def test_plan_bundle_is_validated_and_used(self):
        plan = SaasPlan.objects.create(
            code="test-bundle",
            name="Test Bundle",
            included_modules=["SORA_SALES_CRM"],
        )
        result = provision_tenant(
            company_name="Plan Workspace",
            admin_email="plan-owner@example.com",
            password=secrets.token_urlsafe(24),
            plan=plan,
            module_codes=[],
        )
        self.assertEqual(
            list(
                TenantModule.objects.filter(tenant=result["tenant"]).values_list(
                    "module__code", flat=True
                )
            ),
            ["SORA_SALES_CRM"],
        )


class DemoWorkspaceGuardTests(TestCase):
    def test_non_demo_workspace_is_rejected_without_explicit_override(self):
        tenant = Tenant.objects.create(
            company_name="Real Workspace",
            slug="real-workspace",
            admin_email="real@example.com",
            is_demo=False,
        )
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(CommandError):
                require_demo_workspace(tenant)
