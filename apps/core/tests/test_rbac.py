from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from apps.core.models import Permission, Role, RolePermission, User, UserRole
from apps.core.permissions import clear_access_cache, get_access
from apps.core.services import RBAC_ROLE_DEFINITIONS, provision_tenant_rbac
from apps.core.tenancy import tenant_context
from apps.saas.models import SaasModule, Tenant, TenantMembership, TenantModule
from apps.saas.services import issue_tenant_license, provision_tenant
from apps.settings_center.forms import RoleForm


class TenantScopedRBACTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.tenant_a = Tenant.objects.create(
            company_name="Workspace A",
            slug="workspace-a",
            admin_email="owner-a@example.com",
        )
        cls.tenant_b = Tenant.objects.create(
            company_name="Workspace B",
            slug="workspace-b",
            admin_email="owner-b@example.com",
        )
        cls.user = User.objects.create_user(
            email="member@example.com",
            username="member",
            password="test-password",
            role="admin",
        )
        cls.other_user = User.objects.create_user(
            email="other@example.com",
            username="other",
            password="test-password",
        )
        cls.membership_a = TenantMembership.objects.create(
            tenant=cls.tenant_a,
            user=cls.user,
            role="owner",
            status="active",
        )
        cls.membership_b = TenantMembership.objects.create(
            tenant=cls.tenant_b,
            user=cls.user,
            role="member",
            status="active",
        )
        cls.sales_module = SaasModule.objects.get(code="SORA_SALES_CRM")
        TenantModule.objects.create(
            tenant=cls.tenant_a,
            module=cls.sales_module,
            is_enabled=True,
            source="manual",
        )
        issue_tenant_license(
            cls.tenant_a,
            organization_email=cls.tenant_a.admin_email,
            module_codes=["SORA_SALES_CRM"],
            max_users=10,
            actor=cls.user,
        )

    def setUp(self):
        clear_access_cache(self.user)
        clear_access_cache(self.other_user)

    def create_role(self, tenant, name, module="sales", action="view"):
        with tenant_context(tenant):
            role = Role.objects.create(
                name=name,
                display_name=name.title(),
                created_at=timezone.now(),
            )
            permission, _ = Permission.objects.get_or_create(
                module=module,
                action=action,
                defaults={"name": f"{action.title()} {module}"},
            )
            RolePermission.objects.create(
                role_id=role.id,
                permission_id=permission.id,
            )
            return role

    def test_membership_role_changes_between_workspaces(self):
        with tenant_context(self.tenant_a):
            access_a = get_access(self.user)
        with tenant_context(self.tenant_b):
            access_b = get_access(self.user)

        self.assertTrue(access_a.is_admin)
        self.assertFalse(access_b.is_admin)
        self.assertFalse(access_b.has_module("sales"))
        self.assertIsNot(access_a, access_b)

    def test_legacy_global_admin_role_does_not_grant_workspace_access(self):
        self.user.role = "admin"
        self.user.save(update_fields=["role"])
        clear_access_cache(self.user)

        with tenant_context(self.tenant_b):
            access = get_access(self.user)

        self.assertFalse(access.is_admin)
        self.assertEqual(access.module_roles, {})
        self.assertFalse(access.can("settings", "manage"))

    def test_role_assignments_do_not_leak_between_workspaces(self):
        role_a = self.create_role(self.tenant_a, "sales_rep")
        with tenant_context(self.tenant_a):
            UserRole.objects.create(user_id=self.user.id, role_id=role_a.id)

        clear_access_cache(self.user)
        with tenant_context(self.tenant_a):
            access_a = get_access(self.user)
        with tenant_context(self.tenant_b):
            access_b = get_access(self.user)

        self.assertTrue(access_a.can("sales", "view"))
        self.assertFalse(access_b.can("sales", "view"))
        self.assertFalse(access_b.has_module("sales"))

    def test_same_role_name_is_independent_in_each_workspace(self):
        role_a = self.create_role(self.tenant_a, "custom_sales", "sales", "view")
        role_b = self.create_role(self.tenant_b, "custom_sales", "crm", "view")
        self.assertNotEqual(role_a.id, role_b.id)
        TenantMembership.objects.create(
            tenant=self.tenant_a,
            user=self.other_user,
            role="member",
            status="active",
        )
        TenantMembership.objects.create(
            tenant=self.tenant_b,
            user=self.other_user,
            role="member",
            status="active",
        )

        with tenant_context(self.tenant_a):
            UserRole.objects.create(user_id=self.other_user.id, role_id=role_a.id)
        with tenant_context(self.tenant_b):
            UserRole.objects.create(user_id=self.other_user.id, role_id=role_b.id)

        clear_access_cache(self.other_user)
        with tenant_context(self.tenant_a):
            access_a = get_access(self.other_user)
        with tenant_context(self.tenant_b):
            access_b = get_access(self.other_user)

        self.assertTrue(access_a.has_module("sales"))
        self.assertFalse(access_a.has_module("crm"))
        self.assertTrue(access_b.has_module("crm"))
        self.assertFalse(access_b.has_module("sales"))

    def test_disabled_membership_has_no_erp_permissions(self):
        role_a = self.create_role(self.tenant_a, "sales_rep")
        with tenant_context(self.tenant_a):
            UserRole.objects.create(user_id=self.user.id, role_id=role_a.id)
        self.membership_a.status = "disabled"
        self.membership_a.save(update_fields=["status"])
        clear_access_cache(self.user)

        with tenant_context(self.tenant_a):
            access = get_access(self.user)

        self.assertFalse(access.is_admin)
        self.assertFalse(access.has_module("sales"))

    def test_no_membership_has_no_erp_permissions(self):
        with tenant_context(self.tenant_a):
            access = get_access(self.other_user)

        self.assertFalse(access.is_admin)
        self.assertFalse(access.has_module("sales"))

    def test_platform_admin_retains_cross_workspace_access(self):
        self.user.is_platform_admin = True
        self.user.save(update_fields=["is_platform_admin"])
        clear_access_cache(self.user)

        with tenant_context(self.tenant_b):
            access = get_access(self.user)

        self.assertTrue(access.is_admin)
        self.assertTrue(access.can("settings", "manage"))
        self.assertTrue(self.user.is_staff)
        self.assertTrue(self.user.is_superuser)

    def test_non_platform_admin_is_not_django_staff(self):
        self.user.role = "super_admin"
        self.user.save(update_fields=["role"])
        clear_access_cache(self.user)

        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)

    def test_permission_only_role_grants_module_visibility(self):
        role_a = self.create_role(self.tenant_a, "reports_reader", "reports", "view")
        with tenant_context(self.tenant_a):
            UserRole.objects.create(user_id=self.other_user.id, role_id=role_a.id)
            TenantMembership.objects.create(
                tenant=self.tenant_a,
                user=self.other_user,
                role="member",
                status="active",
            )

        clear_access_cache(self.other_user)
        with tenant_context(self.tenant_a):
            access = get_access(self.other_user)

        self.assertTrue(access.has_module("reports"))
        self.assertTrue(access.can("reports", "view"))
        self.assertFalse(access.can("reports", "edit"))

    def test_workspace_role_catalogue_is_idempotent_and_isolated(self):
        roles = provision_tenant_rbac(self.tenant_a)
        self.assertEqual(set(roles), set(RBAC_ROLE_DEFINITIONS))
        with tenant_context(self.tenant_a):
            role_count = Role.objects.count()
            permission_count = RolePermission.objects.count()
            sales_permissions = RolePermission.objects.filter(
                role_id=roles["sales_rep"].id
            ).count()
        self.assertGreater(sales_permissions, 0)

        provision_tenant_rbac(self.tenant_a)
        with tenant_context(self.tenant_a):
            self.assertEqual(Role.objects.count(), role_count)
            self.assertEqual(RolePermission.objects.count(), permission_count)
            self.assertTrue(Role.objects.filter(name="sales_rep").exists())

        with tenant_context(self.tenant_b):
            self.assertEqual(Role.objects.count(), 0)

    def test_new_workspace_provisioning_bootstraps_roles(self):
        result = provision_tenant(
            company_name="Provisioned Workspace",
            admin_email="provisioned-owner@example.com",
            password="test-password",
            module_codes=["SORA_PROJECTS"],
        )
        with tenant_context(result["tenant"]):
            self.assertEqual(Role.objects.count(), len(RBAC_ROLE_DEFINITIONS))
            self.assertTrue(Role.objects.filter(name="sales_rep").exists())
            self.assertGreater(RolePermission.objects.count(), 0)

    def test_licensed_role_form_saves_permissions_without_invalid_relation(self):
        provision_tenant_rbac(self.tenant_a)
        with tenant_context(self.tenant_a):
            view_permission = Permission.objects.get(module="sales", action="view")
            edit_permission = Permission.objects.get(module="sales", action="edit")
            form = RoleForm(
                data={
                    "name": "licensed_sales",
                    "display_name": "Licensed Sales",
                    "description": "Sales only",
                    "permissions": [view_permission.id],
                },
                permission_modules=("sales",),
            )
            self.assertTrue(form.is_valid(), form.errors)
            role = form.save()
            self.assertEqual(
                list(
                    RolePermission.objects.filter(role_id=role.id).values_list(
                        "permission_id", flat=True
                    )
                ),
                [view_permission.id],
            )

            form = RoleForm(
                data={
                    "name": role.name,
                    "display_name": role.display_name,
                    "description": role.description,
                    "permissions": [edit_permission.id],
                },
                instance=role,
                permission_modules=("sales",),
            )
            self.assertTrue(form.is_valid(), form.errors)
            form.save()
            self.assertEqual(
                list(
                    RolePermission.objects.filter(role_id=role.id).values_list(
                        "permission_id", flat=True
                    )
                ),
                [edit_permission.id],
            )

    def test_multi_role_update_uses_workspace_membership(self):
        roles = provision_tenant_rbac(self.tenant_a)
        membership = TenantMembership.objects.create(
            tenant=self.tenant_a,
            user=self.other_user,
            role="member",
            status="active",
        )
        self.client.force_login(self.user)
        response = self.client.post(
            "/settings/multi-roles/update",
            data={
                "user_id": self.other_user.id,
                "primary_role": "manager",
                "additional_roles": [roles["sales_rep"].id],
            },
            HTTP_HOST="localhost",
            secure=True,
        )
        self.assertEqual(response.status_code, 302)
        membership.refresh_from_db()
        self.assertEqual(membership.role, "manager")
        with tenant_context(self.tenant_a):
            self.assertTrue(
                UserRole.objects.filter(
                    user_id=self.other_user.id,
                    role_id=roles["sales_rep"].id,
                ).exists()
            )

        response = self.client.get(
            "/settings/multi-roles",
            HTTP_HOST="localhost",
            secure=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="manager" selected')

    def test_roles_page_uses_permission_ids_for_licensed_filter(self):
        provision_tenant_rbac(self.tenant_a)
        self.client.force_login(self.user)
        response = self.client.get(
            "/settings/roles",
            HTTP_HOST="localhost",
            secure=True,
        )
        self.assertEqual(response.status_code, 200)

    def test_seed_command_requires_workspace_and_does_not_create_users(self):
        user_count = User.objects.count()
        membership_count = TenantMembership.objects.count()
        output = StringIO()
        call_command("seed_data", "--tenant", self.tenant_a.slug, stdout=output)
        self.assertEqual(User.objects.count(), user_count)
        self.assertEqual(TenantMembership.objects.count(), membership_count)
        with tenant_context(self.tenant_a):
            self.assertEqual(Role.objects.count(), len(RBAC_ROLE_DEFINITIONS))
            self.assertGreater(RolePermission.objects.count(), 0)
        self.assertNotIn("temporary password", output.getvalue())
