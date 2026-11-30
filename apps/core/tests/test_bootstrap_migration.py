import importlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def run_bootstrap_migration_scenario(database_path):
    """Verify fresh installs and legacy backfills never choose a tenant implicitly."""
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
    os.environ["DJANGO_DEBUG"] = "1"
    os.environ["DJANGO_SECRET_KEY"] = "unit-bootstrap-migration-secret-not-for-production"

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
        executor.migrate([("core", "0003_user_is_platform_admin")])
        user_apps = executor.loader.project_state(
            [("core", "0003_user_is_platform_admin")]
        ).apps
        User = user_apps.get_model("core", "User")
        legacy_admin = User.objects.create(
            username="legacy-admin",
            email="legacy-admin@example.com",
            password="not-used",
            role="admin",
            status="active",
            is_platform_admin=False,
        )

        target = [("core", "0004_tenant_scope_fields")]
        executor = MigrationExecutor(connection)
        executor.migrate(target)
        old_apps = executor.loader.project_state(target).apps
        Tenant = old_apps.get_model("saas", "Tenant")
        Department = old_apps.get_model("core", "Department")
        MigratedUser = old_apps.get_model("core", "User")

        assert Tenant.objects.count() == 0
        assert not MigratedUser.objects.get(pk=legacy_admin.pk).is_platform_admin

        tenant_a = Tenant.objects.create(
            company_name="Workspace A",
            slug="workspace-a",
            admin_email="a@example.com",
        )
        tenant_b = Tenant.objects.create(
            company_name="Workspace B",
            slug="workspace-b",
            admin_email="b@example.com",
        )
        department = Department.objects.create(
            tenant=None,
            department_code="LEGACY",
            department_name="Legacy Department",
            created_at=timezone.now(),
        )

        migration = importlib.import_module(
            "apps.core.migrations.0005_backfill_tenant_ownership"
        )
        with connection.schema_editor() as schema_editor:
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("VELLDOT_LEGACY_TENANT_SLUG", None)
                try:
                    migration.backfill_tenants(old_apps, schema_editor)
                except RuntimeError as exc:
                    assert "explicit owner" in str(exc)
                else:
                    raise AssertionError("Unscoped legacy rows were accepted without a tenant slug.")
            assert Department.objects.get(pk=department.pk).tenant_id is None

            with patch.dict(os.environ, {"VELLDOT_LEGACY_TENANT_SLUG": "missing"}):
                try:
                    migration.backfill_tenants(old_apps, schema_editor)
                except RuntimeError as exc:
                    assert "were not changed" in str(exc)
                else:
                    raise AssertionError("An unknown tenant slug was accepted.")
            assert Department.objects.get(pk=department.pk).tenant_id is None

            with patch.dict(os.environ, {"VELLDOT_LEGACY_TENANT_SLUG": tenant_b.slug}):
                migration.backfill_tenants(old_apps, schema_editor)

        assert Department.objects.get(pk=department.pk).tenant_id == tenant_b.pk
        assert Tenant.objects.count() == 2
    finally:
        connection.close()


class ExplicitBootstrapMigrationTests(unittest.TestCase):
    def test_fresh_install_and_legacy_backfill_are_explicit(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "bootstrap-migration.sqlite3"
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
                        "from apps.core.tests.test_bootstrap_migration import "
                        "run_bootstrap_migration_scenario; "
                        "run_bootstrap_migration_scenario(sys.argv[1])"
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
                msg=f"Bootstrap migration scenario failed.\nstdout:\n{result.stdout}\n"
                f"stderr:\n{result.stderr}",
            )
