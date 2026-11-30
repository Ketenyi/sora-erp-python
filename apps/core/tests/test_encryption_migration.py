import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
OLD_TARGETS = [
    ("core", "0021_tenant_scoped_rbac"),
    ("saas", "0016_edition_pricing_copy"),
    ("signatures", "0002_velldot_brand_defaults"),
]
NEW_TARGETS = [
    ("core", "0022_encrypt_stored_secrets"),
    ("saas", "0017_encrypt_platform_secrets"),
    ("signatures", "0003_encrypt_stored_secrets"),
]


def run_encryption_migration_scenario(database_path):
    """Exercise populated forward and reverse migrations in a fresh process."""
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
    os.environ["DJANGO_DEBUG"] = "1"
    os.environ["DJANGO_SECRET_KEY"] = "unit-migration-django-secret-not-for-production"
    os.environ["SORA_SECRET_ENCRYPTION_KEY"] = "unit-migration-encryption-key"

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

    from apps.core.crypto import PREFIX, SESSION_ID_PREFIX, decrypt_secret, hash_session_key

    try:
        executor = MigrationExecutor(connection)
        executor.migrate(OLD_TARGETS)
        old_apps = executor.loader.project_state(OLD_TARGETS).apps

        Tenant = old_apps.get_model("saas", "Tenant")
        assert not Tenant.objects.filter(slug="sora-demo").exists()
        assert Tenant.objects.count() == 0
        CompanySetting = old_apps.get_model("core", "CompanySetting")
        SsoSetting = old_apps.get_model("core", "SsoSetting")
        ApiKey = old_apps.get_model("core", "ApiKey")
        Webhook = old_apps.get_model("core", "Webhook")
        UserSession = old_apps.get_model("core", "UserSession")
        MasterCompany = old_apps.get_model("core", "MasterCompany")
        MobileSession = old_apps.get_model("core", "MobileSession")
        UserActivityLog = old_apps.get_model("core", "UserActivityLog")
        PlatformSetting = old_apps.get_model("saas", "PlatformSetting")
        Employee = old_apps.get_model("core", "Employee")
        EmployeeSignature = old_apps.get_model("signatures", "EmployeeSignature")
        WalletPass = old_apps.get_model("signatures", "WalletPass")
        WalletDeviceRegistration = old_apps.get_model("signatures", "WalletDeviceRegistration")

        tenant = Tenant.objects.create(
            company_name="Migration Workspace",
            slug="encryption-migration-workspace",
            admin_email="migration@example.com",
        )
        global_setting = CompanySetting.objects.create(
            tenant=None, setting_key="openai_api_key", setting_value="global-company-secret"
        )
        tenant_setting = CompanySetting.objects.create(
            tenant=tenant, setting_key="zoho_client_secret", setting_value="tenant-company-secret"
        )
        nonsecret_setting = CompanySetting.objects.create(
            tenant=tenant, setting_key="company_name", setting_value="Not a secret"
        )
        sso = SsoSetting.objects.create(provider="migration", client_secret="sso-secret")
        api_key = ApiKey.objects.create(
            user_id=1, name="Migration key", api_key="migration-key", api_secret="api-secret"
        )
        webhook = Webhook.objects.create(
            name="Migration webhook",
            event_type="migration.event",
            url="https://example.com/hook",
            secret="webhook-secret",
        )
        user_session = UserSession.objects.create(user_id=1, session_token="user-session-secret")
        master_company = MasterCompany.objects.create(
            company_name="Migration Legacy",
            company_code="MIGRATION-LEGACY",
            database_name="migration_legacy",
            database_password="database-secret",
        )
        mobile_session = MobileSession.objects.create(
            user_id=1, device_id="migration-device", push_token="mobile-push-secret"
        )
        activity = UserActivityLog.objects.create(
            tenant=tenant,
            user_id=1,
            session_id="raw-activity-session-key",
            activity_type="heartbeat",
        )
        platform_secret = PlatformSetting.objects.create(
            key="migration_platform_secret",
            value="platform-secret",
            value_type="secret",
            label="Migration secret",
        )
        PlatformSetting.objects.create(
            key="migration_platform_text",
            value="ordinary-text",
            value_type="text",
            label="Migration text",
        )
        employee = Employee.objects.create(
            tenant=tenant,
            employee_code="MIG-001",
            first_name="Migration",
            last_name="Employee",
            email="migration-employee@example.com",
            hire_date=date(2026, 1, 1),
            created_by=1,
            created_at=timezone.now(),
        )
        assignment = EmployeeSignature.objects.create(tenant=tenant, employee=employee)
        wallet_pass = WalletPass.objects.create(
            tenant=tenant, assignment=assignment, platform="apple"
        )
        wallet_device = WalletDeviceRegistration.objects.create(
            tenant=tenant,
            pass_record=wallet_pass,
            device_library_identifier="migration-device",
            push_token="wallet-push-secret",
        )

        encrypted_checks = (
            (CompanySetting, global_setting.pk, "setting_value", "global-company-secret"),
            (CompanySetting, tenant_setting.pk, "setting_value", "tenant-company-secret"),
            (SsoSetting, sso.pk, "client_secret", "sso-secret"),
            (ApiKey, api_key.pk, "api_secret", "api-secret"),
            (Webhook, webhook.pk, "secret", "webhook-secret"),
            (UserSession, user_session.pk, "session_token", "user-session-secret"),
            (MasterCompany, master_company.pk, "database_password", "database-secret"),
            (MobileSession, mobile_session.pk, "push_token", "mobile-push-secret"),
            (PlatformSetting, platform_secret.pk, "value", "platform-secret"),
            (WalletDeviceRegistration, wallet_device.pk, "push_token", "wallet-push-secret"),
        )

        executor = MigrationExecutor(connection)
        executor.migrate(NEW_TARGETS)
        new_apps = executor.loader.project_state(NEW_TARGETS).apps
        for model, pk, field, plaintext in encrypted_checks:
            migrated_model = new_apps.get_model(model._meta.app_label, model._meta.object_name)
            row = migrated_model.objects.get(pk=pk)
            stored = getattr(row, field)
            assert stored.startswith(PREFIX), model._meta.object_name
            assert plaintext not in stored, model._meta.object_name
            assert decrypt_secret(stored) == plaintext, model._meta.object_name

        NewCompanySetting = new_apps.get_model("core", "CompanySetting")
        assert NewCompanySetting.objects.get(pk=nonsecret_setting.pk).setting_value == "Not a secret"
        NewPlatformSetting = new_apps.get_model("saas", "PlatformSetting")
        assert NewPlatformSetting.objects.get(key="migration_platform_text").value == "ordinary-text"
        NewActivity = new_apps.get_model("core", "UserActivityLog")
        assert NewActivity.objects.get(pk=activity.pk).session_id == hash_session_key(
            "raw-activity-session-key"
        )

        executor = MigrationExecutor(connection)
        executor.migrate(OLD_TARGETS)
        reversed_apps = executor.loader.project_state(OLD_TARGETS).apps
        for model, pk, field, plaintext in encrypted_checks:
            reversed_model = reversed_apps.get_model(model._meta.app_label, model._meta.object_name)
            assert getattr(reversed_model.objects.get(pk=pk), field) == plaintext
        ReversedActivity = reversed_apps.get_model("core", "UserActivityLog")
        assert ReversedActivity.objects.get(pk=activity.pk).session_id.startswith(SESSION_ID_PREFIX)

        executor = MigrationExecutor(connection)
        executor.migrate(NEW_TARGETS)
        reapplied_apps = executor.loader.project_state(NEW_TARGETS).apps
        for model, pk, field, plaintext in encrypted_checks:
            reapplied_model = reapplied_apps.get_model(model._meta.app_label, model._meta.object_name)
            stored = getattr(reapplied_model.objects.get(pk=pk), field)
            assert stored.startswith(PREFIX), model._meta.object_name
            assert decrypt_secret(stored) == plaintext, model._meta.object_name
    finally:
        connection.close()


class StoredSecretMigrationTests(unittest.TestCase):
    def test_populated_secret_backfills_are_encrypted_and_reversible(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "secret-migration.sqlite3"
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
                        "from apps.core.tests.test_encryption_migration import "
                        "run_encryption_migration_scenario; "
                        "run_encryption_migration_scenario(sys.argv[1])"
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
                msg=f"Encryption migration scenario failed.\nstdout:\n{result.stdout}\n"
                f"stderr:\n{result.stderr}",
            )
