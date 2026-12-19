import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def run_migration_scenario(database_path):
    """Run historical migrations against an isolated default connection."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

    from django.conf import settings as django_settings

    django_settings.DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(database_path),
        }
    }

    import django

    django.setup()

    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor
    from django.utils import timezone

    try:
        executor = MigrationExecutor(connection)
        old_target = [("core", "0020_slaticket_assigned_group_id")]
        executor.migrate(old_target)
        old_apps = executor.loader.project_state(old_target).apps

        Tenant = old_apps.get_model("saas", "Tenant")
        TenantMembership = old_apps.get_model("saas", "TenantMembership")
        User = old_apps.get_model("core", "User")
        Permission = old_apps.get_model("core", "Permission")
        Role = old_apps.get_model("core", "Role")
        RolePermission = old_apps.get_model("core", "RolePermission")
        UserRole = old_apps.get_model("core", "UserRole")
        UserPermission = old_apps.get_model("core", "UserPermission")
        UserModuleRole = old_apps.get_model("core", "UserModuleRole")

        Tenant.objects.all().delete()
        tenant_a = Tenant.objects.create(
            company_name="Migration A",
            slug="migration-a",
            admin_email="a@example.com",
        )
        tenant_b = Tenant.objects.create(
            company_name="Migration B",
            slug="migration-b",
            admin_email="b@example.com",
        )
        active_user = User.objects.create(
            username="active",
            email="active@example.com",
            password="not-used",
            role="admin",
            status="active",
        )
        disabled_user = User.objects.create(
            username="disabled",
            email="disabled@example.com",
            password="not-used",
            role="admin",
            status="active",
        )
        TenantMembership.objects.create(
            tenant=tenant_a,
            user=active_user,
            role="owner",
            status="active",
        )
        TenantMembership.objects.create(
            tenant=tenant_b,
            user=active_user,
            role="member",
            status="active",
        )
        TenantMembership.objects.create(
            tenant=tenant_a,
            user=disabled_user,
            role="member",
            status="disabled",
        )
        permission = Permission.objects.create(
            module="sales",
            action="view",
            name="View sales",
        )
        role = Role.objects.create(
            name="sales_rep",
            display_name="Sales Representative",
            created_at=timezone.now(),
        )
        RolePermission.objects.create(
            role_id=role.id,
            permission_id=permission.id,
        )
        UserRole.objects.create(
            user_id=active_user.id,
            role_id=role.id,
        )
        UserRole.objects.create(
            user_id=disabled_user.id,
            role_id=role.id,
        )
        UserPermission.objects.create(
            user_id=active_user.id,
            permission_id=permission.id,
            granted=1,
        )
        UserPermission.objects.create(
            user_id=disabled_user.id,
            permission_id=permission.id,
            granted=1,
        )
        UserModuleRole.objects.create(
            user_id=active_user.id,
            module_name="sales",
            role_name="rep",
        )
        UserModuleRole.objects.create(
            user_id=disabled_user.id,
            module_name="sales",
            role_name="rep",
        )

        new_target = [("core", "0021_tenant_scoped_rbac")]
        executor = MigrationExecutor(connection)
        executor.migrate(new_target)
        new_apps = executor.loader.project_state(new_target).apps
        NewRole = new_apps.get_model("core", "Role")
        NewRolePermission = new_apps.get_model("core", "RolePermission")
        NewUserRole = new_apps.get_model("core", "UserRole")
        NewUserPermission = new_apps.get_model("core", "UserPermission")
        NewUserModuleRole = new_apps.get_model("core", "UserModuleRole")

        assert NewRole.objects.count() == 2
        assert NewRolePermission.objects.count() == 2
        assert NewUserRole.objects.count() == 2
        assert NewUserPermission.objects.count() == 2
        assert NewUserModuleRole.objects.count() == 2
        assert not NewRole.objects.filter(tenant__isnull=True).exists()
        assert NewUserRole.objects.filter(user_id=disabled_user.id).count() == 0
        assert NewUserPermission.objects.filter(user_id=disabled_user.id).count() == 0
        assert NewUserModuleRole.objects.filter(user_id=disabled_user.id).count() == 0
        assert NewUserRole.objects.filter(
            tenant_id=tenant_a.pk, user_id=active_user.id
        ).count() == 1
        assert NewUserRole.objects.filter(
            tenant_id=tenant_b.pk, user_id=active_user.id
        ).count() == 1
    finally:
        connection.close()


class TenantScopedRBACMigrationTests(unittest.TestCase):
    def test_populated_legacy_rbac_is_copied_only_to_active_members(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "rbac-migration.sqlite3"
            env = os.environ.copy()
            existing_pythonpath = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = os.pathsep.join(
                part for part in (str(PROJECT_ROOT), existing_pythonpath) if part
            )
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import sys; "
                        "from apps.core.tests.test_rbac_migration import "
                        "run_migration_scenario; "
                        "run_migration_scenario(sys.argv[1])"
                    ),
                    str(database_path),
                ],
                cwd=PROJECT_ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=300,
                check=False,
            )
            self.assertEqual(
                result.returncode,
                0,
                msg=f"Migration scenario failed.\nstdout:\n{result.stdout}\n"
                f"stderr:\n{result.stderr}",
            )
