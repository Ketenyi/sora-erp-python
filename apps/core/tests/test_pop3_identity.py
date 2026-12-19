from unittest.mock import patch

from django.test import TestCase

from apps.core.mail import verify_identity
from apps.core.models import EmailIdentity
from apps.core.tenancy import tenant_context
from apps.helpdesk.models import HelpdeskSetting
from apps.helpdesk.services import poll_mailbox
from apps.saas.models import Tenant
from apps.settings_center.forms import EmailIdentityForm


class Pop3IdentityTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(
            company_name="POP3 Test",
            slug="pop3-test",
            admin_email="pop3@example.com",
        )

    def test_pop3_identity_password_is_encrypted_and_verified(self):
        with tenant_context(self.tenant):
            identity = EmailIdentity.objects.create(
                name="POP3 identity",
                module="system",
                from_name="Velldot",
                from_email="pop3@example.com",
                smtp_host="smtp.example.com",
                smtp_username="smtp-user",
                smtp_password="smtp-secret",
                inbound_protocol="pop3",
                pop3_host="pop.example.com",
                pop3_port=995,
                pop3_username="pop-user",
                pop3_password="pop-secret",
                pop3_encryption="ssl",
            )

        self.assertNotEqual(identity.pop3_password, "pop-secret")
        self.assertEqual(identity.pop3_password_plain, "pop-secret")

        connection = type("Connection", (), {})()
        connection_open = patch(
            "apps.core.mail.get_connection",
            return_value=connection,
        )
        pop3 = patch("apps.core.mail.poplib.POP3_SSL")
        with connection_open as get_connection, pop3 as pop3_ssl:
            connection.open = lambda: None
            connection.close = lambda: None
            get_connection.return_value = connection
            mailbox = pop3_ssl.return_value
            mailbox.stat.return_value = (0, 0)
            ok, detail = verify_identity(identity)

        self.assertTrue(ok, detail)
        pop3_ssl.assert_called_once_with(
            "pop.example.com", 995, timeout=20
        )
        mailbox.user.assert_called_once_with("pop-user")
        mailbox.pass_.assert_called_once_with("pop-secret")
        mailbox.quit.assert_called_once_with()

    def test_pop3_form_does_not_require_imap_fields(self):
        form = EmailIdentityForm(
            data={
                "name": "POP3 identity",
                "module": "system",
                "from_name": "Velldot",
                "from_email": "pop3@example.com",
                "reply_to": "",
                "smtp_host": "smtp.example.com",
                "smtp_port": "587",
                "smtp_username": "smtp-user",
                "smtp_password": "smtp-secret",
                "smtp_encryption": "tls",
                "inbound_protocol": "pop3",
                "pop3_host": "pop.example.com",
                "pop3_port": "995",
                "pop3_username": "pop-user",
                "pop3_password": "pop-secret",
                "pop3_encryption": "ssl",
                "signature": "",
                "is_default": False,
                "is_active": True,
            }
        )
        self.assertTrue(form.is_valid(), form.errors.as_json())

    def test_pop3_mailbox_polling_ingests_uidl_messages(self):
        with tenant_context(self.tenant):
            identity = EmailIdentity.objects.create(
                name="POP3 helpdesk",
                module="helpdesk",
                from_name="Support",
                from_email="support@example.com",
                smtp_host="smtp.example.com",
                inbound_protocol="pop3",
                pop3_host="pop.example.com",
                pop3_username="support",
                pop3_password="pop-secret",
                pop3_encryption="ssl",
            )
            setting = HelpdeskSetting.objects.create(
                mailbox_identity=identity,
                mailbox_active=True,
            )

        mailbox = type("Mailbox", (), {})()
        mailbox.uidl = lambda: (
            b"+OK",
            [b"1 uid-one", b"2 uid-two"],
            b"",
        )
        mailbox.retr = lambda sequence: (
            b"+OK",
            [b"From: client@example.com", b"", b"Hello"],
            b"",
        )
        mailbox.quit = lambda: None

        with patch(
            "apps.helpdesk.services._connect_pop3",
            return_value=mailbox,
        ), patch(
            "apps.helpdesk.services.ingest_email",
            return_value={"status": "processed", "created": True},
        ) as ingest:
            summary = poll_mailbox(setting, limit=50)

        self.assertEqual(summary["processed"], 2)
        self.assertEqual(ingest.call_count, 2)
        with tenant_context(self.tenant):
            setting.refresh_from_db()
        self.assertEqual(setting.last_pop_uid, "uid-two")
