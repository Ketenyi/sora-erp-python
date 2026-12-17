import hashlib
import hmac
import json
import time
from datetime import date
from unittest.mock import patch

from django.contrib.sessions.backends.base import SessionBase
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from apps.core.crypto import (
    PREFIX,
    SESSION_ID_PREFIX,
    decrypt_secret,
    encrypt_secret,
    hash_session_key,
    is_encrypted,
)
from apps.core.models import (
    ApiKey,
    CompanySetting,
    Employee,
    MasterCompany,
    MobileSession,
    SsoSetting,
    User,
    UserActivityLog,
    UserSession,
    Webhook,
)
from apps.core.services import COMPANY_SECRET_KEYS, get_company_settings, save_company_settings
from apps.core.tenancy import tenant_context
from apps.core.views import presence_update
from apps.saas.forms import PlatformSettingsForm
from apps.saas.gateways import _config, gateway_status, mpesa_callback_token_valid
from apps.saas.models import PlatformSetting, Tenant
from apps.saas.services import platform_settings, send_platform_mail
from apps.saas.views import stripe_webhook
from apps.settings_center.forms import OpenAiForm
from apps.signatures.models import EmployeeSignature, WalletDeviceRegistration, WalletPass
from apps.signatures.public_views import apple_register


class SecretCryptoTests(TestCase):
    def test_secret_round_trip_is_prefixed_and_non_deterministic(self):
        first = encrypt_secret("unit-test-secret")
        second = encrypt_secret("unit-test-secret")

        self.assertTrue(is_encrypted(first))
        self.assertNotEqual(first, second)
        self.assertNotIn("unit-test-secret", first)
        self.assertEqual(decrypt_secret(first), "unit-test-secret")
        self.assertEqual(decrypt_secret("legacy-plaintext"), "legacy-plaintext")
        self.assertEqual(decrypt_secret(PREFIX + "invalid"), "")
        self.assertEqual(encrypt_secret(first), first)

    @override_settings(SORA_SECRET_ENCRYPTION_KEY="a-different-unit-test-key")
    def test_ciphertext_cannot_be_read_with_another_key(self):
        encrypted = encrypt_secret("key-bound-secret")
        with override_settings(SORA_SECRET_ENCRYPTION_KEY="original-unit-test-key"):
            self.assertEqual(decrypt_secret(encrypted), "")

    def test_session_digest_is_stable_prefixed_and_key_bound(self):
        first = hash_session_key("authenticated-session-key")
        second = hash_session_key("authenticated-session-key")

        self.assertEqual(first, second)
        self.assertTrue(first.startswith(SESSION_ID_PREFIX))
        self.assertNotIn("authenticated-session-key", first)
        self.assertEqual(len(first), len(SESSION_ID_PREFIX) + 64)
        self.assertEqual(hash_session_key(first), first)
        self.assertEqual(hash_session_key(""), "")
        with override_settings(SORA_SECRET_ENCRYPTION_KEY="another-unit-test-key"):
            self.assertNotEqual(hash_session_key("authenticated-session-key"), first)


class StoredSecretTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.tenant = Tenant.objects.create(
            company_name="Encryption Workspace",
            slug="encryption-workspace",
            admin_email="owner@example.com",
        )
        cls.user = User.objects.create_user(
            email="person@example.com",
            username="encryption-person",
            password="not-used-in-these-tests",
        )

    def test_company_secret_keys_are_encrypted_centrally(self):
        values = {key: f"unit-test-{key}" for key in COMPANY_SECRET_KEYS}
        save_company_settings(values, tenant=self.tenant)

        with tenant_context(self.tenant):
            stored = get_company_settings()
        for key, plaintext in values.items():
            with self.subTest(key=key):
                self.assertTrue(stored[key].startswith(PREFIX))
                self.assertNotIn(plaintext, stored[key])
                self.assertEqual(decrypt_secret(stored[key]), plaintext)

    def test_blank_ai_secret_keeps_existing_ciphertext(self):
        save_company_settings(
            {"openai_api_key": "unit-test-openai-key", "openai_model": "test-model"},
            tenant=self.tenant,
        )
        with tenant_context(self.tenant):
            existing = get_company_settings()
            form = OpenAiForm(
                data={
                    "openai_enabled": "on",
                    "openai_api_key": "",
                    "openai_model": "test-model",
                },
                initial_settings=existing,
            )
            self.assertTrue(form.is_valid(), form.errors)
            form.save()
            stored = get_company_settings()

        self.assertEqual(stored["openai_api_key"], existing["openai_api_key"])
        self.assertEqual(decrypt_secret(stored["openai_api_key"]), "unit-test-openai-key")

    def test_sso_and_legacy_model_secrets_round_trip(self):
        sso = SsoSetting.objects.create(provider="unit-test", client_secret="sso-secret")
        api_key = ApiKey.objects.create(
            user_id=self.user.id, name="Unit key", api_key="unit-key", api_secret="api-secret"
        )
        webhook = Webhook.objects.create(
            name="Unit webhook", event_type="unit.event", url="https://example.com/hook", secret="hook-secret"
        )
        session = UserSession.objects.create(user_id=self.user.id, session_token="session-secret")
        company = MasterCompany.objects.create(
            company_name="Legacy Company",
            company_code="LEGACY-UNIT",
            database_name="legacy_unit",
            database_password="database-secret",
        )
        mobile = MobileSession.objects.create(
            user_id=self.user.id, device_id="unit-device", push_token="mobile-push-secret"
        )

        for instance, field, plaintext in (
            (sso, "client_secret", "sso-secret"),
            (api_key, "api_secret", "api-secret"),
            (webhook, "secret", "hook-secret"),
            (session, "session_token", "session-secret"),
            (company, "database_password", "database-secret"),
            (mobile, "push_token", "mobile-push-secret"),
        ):
            with self.subTest(model=type(instance).__name__):
                instance.refresh_from_db()
                self.assertTrue(getattr(instance, field).startswith(PREFIX))
                self.assertEqual(getattr(instance, f"{field}_plain"), plaintext)

    def test_platform_settings_stay_ciphertext_unless_explicitly_revealed(self):
        row = PlatformSetting.objects.create(
            key="unit_platform_secret",
            value="platform-unit-secret",
            value_type="secret",
            label="Unit secret",
        )

        self.assertTrue(row.value.startswith(PREFIX))
        self.assertTrue(platform_settings()["unit_platform_secret"].startswith(PREFIX))
        self.assertEqual(
            platform_settings(reveal_secrets=True)["unit_platform_secret"],
            "platform-unit-secret",
        )

        form = PlatformSettingsForm(
            rows=[row], data={"setting_unit_platform_secret": ""}
        )
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        row.refresh_from_db()
        self.assertEqual(decrypt_secret(row.value), "platform-unit-secret")

        PlatformSetting.objects.filter(pk=row.pk).update(value="")
        form = PlatformSettingsForm(
            rows=[row], data={"setting_unit_platform_secret": "replacement-unit-secret"}
        )
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        row.refresh_from_db()
        self.assertTrue(row.value.startswith(PREFIX))
        self.assertEqual(decrypt_secret(row.value), "replacement-unit-secret")

    def test_gateway_runtime_reveals_credentials_without_exposing_status(self):
        PlatformSetting.objects.update_or_create(
            key="stripe_enabled",
            defaults={"value": "true", "value_type": "bool", "label": "Stripe"},
        )
        PlatformSetting.objects.update_or_create(
            key="stripe_publishable_key",
            defaults={"value": "pk_unit_test", "value_type": "text", "label": "Publishable"},
        )
        PlatformSetting.objects.update_or_create(
            key="stripe_secret_key",
            defaults={"value": "sk_unit_test", "value_type": "secret", "label": "Secret"},
        )
        PlatformSetting.objects.update_or_create(
            key="mpesa_callback_token",
            defaults={"value": "callback-unit-secret", "value_type": "secret", "label": "Callback"},
        )

        self.assertEqual(_config()["stripe_secret_key"], "sk_unit_test")
        self.assertTrue(gateway_status()["stripe"]["ready"])
        self.assertNotIn("sk_unit_test", json.dumps(gateway_status()))
        request = RequestFactory().get("/billing/gateway/mpesa/callback/?token=callback-unit-secret")
        self.assertTrue(mpesa_callback_token_valid(request))

    def test_stripe_webhook_uses_decrypted_secret(self):
        secret = "whsec_unit_test"
        PlatformSetting.objects.update_or_create(
            key="stripe_webhook_secret",
            defaults={"value": secret, "value_type": "secret", "label": "Webhook"},
        )
        payload = json.dumps({"id": "evt_unit_test", "type": "ping"}).encode()
        timestamp = str(int(time.time()))
        signature = hmac.new(
            secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
        ).hexdigest()
        request = RequestFactory().post(
            "/billing/gateway/stripe/webhook/",
            data=payload,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=f"t={timestamp},v1={signature}",
        )

        self.assertEqual(stripe_webhook(request).status_code, 200)

    def test_platform_smtp_uses_decrypted_password(self):
        PlatformSetting.objects.update_or_create(
            key="saas_smtp_host",
            defaults={"value": "smtp.example.com", "value_type": "text", "label": "SMTP host"},
        )
        PlatformSetting.objects.update_or_create(
            key="saas_smtp_password",
            defaults={"value": "smtp-unit-secret", "value_type": "secret", "label": "SMTP password"},
        )
        with patch("apps.saas.services.get_connection") as get_connection, patch(
            "apps.saas.services.EmailMultiAlternatives"
        ) as mail_class:
            mail_class.return_value.send.return_value = 1
            self.assertTrue(send_platform_mail("Unit subject", "Unit body", ["person@example.com"]))

        self.assertEqual(get_connection.call_args.kwargs["password"], "smtp-unit-secret")
        mail_class.return_value.send.assert_called_once_with(fail_silently=False)

    def test_presence_heartbeat_reuses_hashed_session_identifier(self):
        factory = RequestFactory()
        session = SessionBase()
        session._session_key = "raw-authenticated-session-key"

        with tenant_context(self.tenant):
            first = factory.post("/api/presence/update")
            first.user = self.user
            first.session = session
            self.assertEqual(presence_update(first).status_code, 200)

            second = factory.post("/api/presence/update?from=second")
            second.user = self.user
            second.session = session
            self.assertEqual(presence_update(second).status_code, 200)
            rows = list(UserActivityLog.objects.filter(activity_type="heartbeat"))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].session_id, hash_session_key(session.session_key))
        self.assertNotIn(session.session_key, rows[0].session_id)
        self.assertEqual(rows[0].page_url, "/api/presence/update")

    def test_wallet_registration_encrypts_create_and_update_paths(self):
        now = timezone.now()
        with tenant_context(self.tenant):
            employee = Employee.objects.create(
                employee_code="ENC-001",
                first_name="Wallet",
                last_name="Person",
                email="wallet@example.com",
                hire_date=date(2026, 1, 1),
                created_by=self.user.id,
                created_at=now,
            )
            assignment = EmployeeSignature.objects.create(employee=employee)
            pass_record = WalletPass.objects.create(assignment=assignment, platform="apple")
            raw_auth_token = pass_record.rotate_auth_token()
            save_company_settings(
                {"apple_wallet_pass_type_id": "pass.unit.test"}, tenant=self.tenant
            )

            def register(token):
                request = RequestFactory().post(
                    f"/wallet/apple/v1/devices/unit-device/registrations/{pass_record.serial}",
                    data=json.dumps({"pushToken": token}),
                    content_type="application/json",
                    HTTP_AUTHORIZATION=f"ApplePass {raw_auth_token}",
                )
                return apple_register(request, "unit-device", "pass.unit.test", pass_record.serial)

            self.assertEqual(register("first-push-token").status_code, 201)
            self.assertEqual(register("replacement-push-token").status_code, 200)
            registration = WalletDeviceRegistration.objects.get(
                pass_record=pass_record, device_library_identifier="unit-device"
            )

        self.assertTrue(registration.push_token.startswith(PREFIX))
        self.assertNotIn("replacement-push-token", registration.push_token)
        self.assertEqual(registration.push_token_plain, "replacement-push-token")
