import re
import secrets
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import UUID, uuid4

from django.contrib.messages import get_messages
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.db import SessionStore
from django.db import connection
from django.test import RequestFactory, TestCase
from django.utils import timezone

from apps.accounts.services import post_invoice
from apps.core.models import (
    ChartOfAccount,
    Client,
    Invoice,
    InvoiceItem,
    JournalEntry,
    JournalEntryLine,
    Payment,
    Product,
    Quote,
    QuoteItem,
    User,
)
from apps.core.permissions import clear_access_cache
from apps.core.tenancy import tenant_context
from apps.invoices.views import invoice_create, invoice_edit, invoice_pay, invoice_send, invoice_view
from apps.saas.models import Tenant, TenantMembership
from apps.sales.views import quote_approve, quote_convert, quote_edit


class InvoiceWorkflowTests(TestCase):
    @classmethod
    def setUpClass(cls):
        # The runtime models already contain these production fields, while the
        # checked-in migration history is intentionally outside this task. Keep
        # the isolated test database aligned without changing migration files.
        cls._added_schema = []
        with connection.cursor() as cursor:
            payment_columns = {
                row.name
                for row in connection.introspection.get_table_description(
                    cursor, Payment._meta.db_table
                )
            }
            payment_constraints = connection.introspection.get_constraints(
                cursor, Payment._meta.db_table
            )
            invoice_constraints = connection.introspection.get_constraints(
                cursor, Invoice._meta.db_table
            )
        with connection.schema_editor() as editor:
            if "idempotency_key" not in payment_columns:
                field = Payment._meta.get_field("idempotency_key")
                editor.add_field(Payment, field)
                cls._added_schema.append(("field", Payment, field))
            payment_unique = next(
                constraint
                for constraint in Payment._meta.constraints
                if constraint.name == "uniq_payment_idempotency_per_tenant"
            )
            if payment_unique.name not in payment_constraints:
                editor.add_constraint(Payment, payment_unique)
                cls._added_schema.append(("constraint", Payment, payment_unique))
            invoice_unique = next(
                constraint
                for constraint in Invoice._meta.constraints
                if constraint.name == "uniq_invoice_quote_per_tenant"
            )
            if invoice_unique.name not in invoice_constraints:
                editor.add_constraint(Invoice, invoice_unique)
                cls._added_schema.append(("constraint", Invoice, invoice_unique))
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        with connection.schema_editor() as editor:
            for kind, model, item in reversed(cls._added_schema):
                if kind == "constraint":
                    editor.remove_constraint(model, item)
                else:
                    editor.remove_field(model, item)

    @classmethod
    def setUpTestData(cls):
        cls.password = secrets.token_urlsafe(24)
        cls.tenant = Tenant.objects.create(
            company_name="Invoice Workflow Workspace",
            slug="invoice-workflow-workspace",
            admin_email="owner@example.com",
        )
        cls.user = User.objects.create_user(
            email="invoices@example.com",
            username="invoice-owner",
            password=cls.password,
        )
        cls.membership = TenantMembership.objects.create(
            tenant=cls.tenant,
            user=cls.user,
            role="owner",
            status="active",
        )
        with tenant_context(cls.tenant):
            cls.customer = Client.objects.create(
                client_code="CLI-INV-001",
                company_name="Invoice Client",
                contact_person="Accounts",
                email="billing@example.com",
            )
            cls.product = Product.objects.create(
                product_code="PRD-INV-001",
                sku="SKU-INV-001",
                name="Consulting",
                description="Consulting services",
                unit_price=Decimal("100.00"),
            )
            now = timezone.now()
            cls.receivable = ChartOfAccount.objects.create(
                account_code="1100",
                account_name="Accounts Receivable",
                account_type="asset",
                normal_balance="debit",
                created_by=cls.user.id,
                created_at=now,
            )
            cls.revenue = ChartOfAccount.objects.create(
                account_code="4000",
                account_name="Sales Revenue",
                account_type="revenue",
                normal_balance="credit",
                created_by=cls.user.id,
                created_at=now,
            )
            cls.vat = ChartOfAccount.objects.create(
                account_code="2100",
                account_name="Output VAT",
                account_type="liability",
                normal_balance="credit",
                created_by=cls.user.id,
                created_at=now,
            )
            cls.cash = ChartOfAccount.objects.create(
                account_code="1000",
                account_name="Cash",
                account_type="asset",
                normal_balance="debit",
                created_by=cls.user.id,
                created_at=now,
            )

    def setUp(self):
        clear_access_cache(self.user)
        self.factory = RequestFactory()

    def _request(self, method, path, data=None):
        request = getattr(self.factory, method)(path, data=data or {})
        request.user = self.user
        request.tenant = self.tenant
        request.membership = self.membership
        request.enabled_module_codes = set()
        request.session = SessionStore()
        request._messages = FallbackStorage(request)
        return request

    def _call(self, view, request, *args):
        with tenant_context(self.tenant):
            return view(request, *args)

    def _message_text(self, request):
        return " ".join(str(message) for message in get_messages(request))

    def _invoice_data(
        self,
        *,
        status="sent",
        unit_price="100.00",
        tax_rate="16.00",
        initial_forms=0,
    ):
        today = date.today()
        return {
            "client": self.customer.id,
            "invoice_date": today.isoformat(),
            "due_date": (today + timedelta(days=30)).isoformat(),
            "status": status,
            "payment_terms": "Net 30",
            "lpo_number": "",
            "bank_account": "",
            "discount_amount": "0.00",
            "tax_rate": tax_rate,
            "notes": "Workflow test",
            "items-TOTAL_FORMS": "1",
            "items-INITIAL_FORMS": str(initial_forms),
            "items-MIN_NUM_FORMS": "0",
            "items-MAX_NUM_FORMS": "1000",
            "items-0-product": self.product.id,
            "items-0-description": "Consulting",
            "items-0-quantity": "1.00",
            "items-0-unit_price": unit_price,
            "items-0-discount": "0.00",
        }

    def _payment_data(self, key, amount, method="cash"):
        return {
            "idempotency_key": str(key),
            "amount": str(amount),
            "payment_method": method,
            "payment_date": date.today().isoformat(),
            "reference_number": "TEST-RECEIPT",
            "notes": "",
        }

    def _quote_data(self, status="approved", initial_forms=0):
        today = date.today()
        return {
            "client": self.customer.id,
            "assigned_to": self.user.id,
            "bank_account": "",
            "issue_date": today.isoformat(),
            "valid_until": (today + timedelta(days=30)).isoformat(),
            "status": status,
            "discount_amount": "0.00",
            "tax_rate": "0.00",
            "notes": "Quote test",
            "terms_conditions": "",
            "items-TOTAL_FORMS": "1",
            "items-INITIAL_FORMS": str(initial_forms),
            "items-MIN_NUM_FORMS": "0",
            "items-MAX_NUM_FORMS": "1000",
            "items-0-product": self.product.id,
            "items-0-description": "Consulting",
            "items-0-quantity": "1.00",
            "items-0-unit_price": "100.00",
            "items-0-discount": "0.00",
        }

    def _create_invoice(self, status="draft", *, paid_amount="0.00"):
        with tenant_context(self.tenant):
            invoice = Invoice.objects.create(
                invoice_number=f"INV-TEST-{uuid4().hex[:12]}",
                client_id=self.customer.id,
                invoice_date=date.today(),
                due_date=date.today() + timedelta(days=30),
                status=status,
                subtotal=Decimal("100.00"),
                discount_amount=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                total_amount=Decimal("100.00"),
                paid_amount=Decimal(paid_amount),
                created_by=self.user.id,
            )
            InvoiceItem.objects.create(
                invoice_id=invoice.id,
                product_id=self.product.id,
                description="Consulting",
                quantity=Decimal("1.00"),
                unit_price=Decimal("100.00"),
                discount=Decimal("0.00"),
                total=Decimal("100.00"),
            )
            if status not in {"draft", "cancelled"}:
                post_invoice(invoice, user_id=self.user.id)
            return invoice

    def _create_quote(self, status="approved"):
        with tenant_context(self.tenant):
            quote = Quote.objects.create(
                quote_number=f"QUO-TEST-{uuid4().hex[:12]}",
                client_id=self.customer.id,
                assigned_to=self.user.id,
                issue_date=date.today(),
                valid_until=date.today() + timedelta(days=30),
                status=status,
                subtotal=Decimal("100.00"),
                discount_amount=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                total_amount=Decimal("100.00"),
                created_by=self.user.id,
            )
            QuoteItem.objects.create(
                quote_id=quote.id,
                product_id=self.product.id,
                description="Consulting",
                quantity=Decimal("1.00"),
                unit_price=Decimal("100.00"),
                discount=Decimal("0.00"),
                total=Decimal("100.00"),
            )
            return quote

    def test_new_invoice_rejects_non_draft_or_sent_initial_states(self):
        for status in ("paid", "partial", "cancelled", "overdue"):
            with self.subTest(status=status):
                request = self._request(
                    "post", "/invoices/store", self._invoice_data(status=status)
                )
                response = self._call(invoice_create, request)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Select a valid choice")
                with tenant_context(self.tenant):
                    self.assertEqual(Invoice.objects.count(), 0)

    def test_draft_invoice_edit_preserves_paid_amount(self):
        invoice = self._create_invoice(paid_amount="7.50")
        request = self._request(
            "post",
            f"/invoices/update/{invoice.id}",
            self._invoice_data(
                status="draft", unit_price="120.00", tax_rate="0.00", initial_forms=1
            ),
        )
        response = self._call(invoice_edit, request, invoice.id)
        self.assertEqual(response.status_code, 302)
        with tenant_context(self.tenant):
            invoice.refresh_from_db()
            self.assertEqual(invoice.status, "draft")
            self.assertEqual(invoice.total_amount, Decimal("120.00"))
            self.assertEqual(invoice.paid_amount, Decimal("7.50"))
            self.assertEqual(InvoiceItem.objects.filter(invoice_id=invoice.id).count(), 1)
        view_request = self._request("get", f"/invoices/view/{invoice.id}")
        view_response = self._call(invoice_view, view_request, invoice.id)
        self.assertContains(view_response, f"/invoices/edit/{invoice.id}")

    def test_issued_invoice_edit_is_rejected_and_view_disables_edit(self):
        invoice = self._create_invoice(status="sent")
        request = self._request(
            "post",
            f"/invoices/update/{invoice.id}",
            self._invoice_data(unit_price="120.00", tax_rate="0.00", initial_forms=1),
        )
        response = self._call(invoice_edit, request, invoice.id)
        self.assertEqual(response.status_code, 302)
        self.assertIn("credit/correction", self._message_text(request))
        with tenant_context(self.tenant):
            invoice.refresh_from_db()
            self.assertEqual(invoice.total_amount, Decimal("100.00"))
        view_request = self._request("get", f"/invoices/view/{invoice.id}")
        view_response = self._call(invoice_view, view_request, invoice.id)
        self.assertNotContains(view_response, f"/invoices/edit/{invoice.id}")
        self.assertContains(view_response, f"/invoices/pay/{invoice.id}")

    def test_issued_invoice_create_posts_balanced_general_ledger(self):
        request = self._request("post", "/invoices/store", self._invoice_data())
        response = self._call(invoice_create, request)
        self.assertEqual(response.status_code, 302)
        with tenant_context(self.tenant):
            invoice = Invoice.objects.get()
            self.assertEqual(invoice.status, "sent")
            self.assertEqual(invoice.paid_amount, Decimal("0.00"))
            self.assertEqual(invoice.total_amount, Decimal("116.00"))
            entry = JournalEntry.objects.get(entry_number=f"INV-{invoice.invoice_number}")
            lines = JournalEntryLine.objects.filter(journal_entry_id=entry.id)
            debit = sum(line.amount for line in lines if line.entry_type == "debit")
            credit = sum(line.amount for line in lines if line.entry_type == "credit")
            self.assertEqual(debit, Decimal("116.00"))
            self.assertEqual(credit, Decimal("116.00"))
            self.receivable.refresh_from_db()
            self.revenue.refresh_from_db()
            self.vat.refresh_from_db()
            self.assertEqual(self.receivable.current_balance, Decimal("116.00"))
            self.assertEqual(self.revenue.current_balance, Decimal("-100.00"))
            self.assertEqual(self.vat.current_balance, Decimal("-16.00"))

    def test_draft_invoice_send_posts_once_on_retry(self):
        invoice = self._create_invoice()
        responses = []
        with patch(
            "apps.invoices.views._invoice_document",
            return_value=(b"pdf", self.customer, {}),
        ), patch("apps.invoices.views.send_template_email", return_value=True):
            for _ in range(2):
                request = self._request("post", f"/invoices/send/{invoice.id}")
                responses.append(self._call(invoice_send, request, invoice.id))
        self.assertTrue(all(response.status_code == 302 for response in responses))
        with tenant_context(self.tenant):
            invoice.refresh_from_db()
            self.assertEqual(invoice.status, "sent")
            self.assertEqual(
                JournalEntry.objects.filter(
                    entry_number=f"INV-{invoice.invoice_number}"
                ).count(),
                1,
            )

    def test_invoice_send_mapping_failure_keeps_draft_and_explains_email(self):
        invoice = self._create_invoice()
        with tenant_context(self.tenant):
            self.revenue.delete()
        with patch(
            "apps.invoices.views._invoice_document",
            return_value=(b"pdf", self.customer, {}),
        ), patch("apps.invoices.views.send_template_email", return_value=True):
            request = self._request("post", f"/invoices/send/{invoice.id}")
            response = self._call(invoice_send, request, invoice.id)
        self.assertEqual(response.status_code, 302)
        message = self._message_text(request)
        self.assertIn("email may already have been sent", message)
        self.assertIn("4000", message)
        with tenant_context(self.tenant):
            invoice.refresh_from_db()
            self.assertEqual(invoice.status, "draft")
            self.assertEqual(JournalEntry.objects.count(), 0)

    def test_payment_form_get_renders_required_hidden_uuid(self):
        invoice = self._create_invoice(status="sent")
        request = self._request("get", f"/invoices/pay/{invoice.id}")
        response = self._call(invoice_pay, request, invoice.id)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'type="hidden"')
        hidden = re.search(
            r'<input\b[^>]*\bname="idempotency_key"[^>]*>',
            response.content.decode(),
        )
        self.assertIsNotNone(hidden)
        value = re.search(r'\bvalue="([^"]+)"', hidden.group(0))
        self.assertIsNotNone(value)
        self.assertEqual(UUID(value.group(1)).version, 4)

    def test_payment_retry_returns_one_payment_and_one_receipt_journal(self):
        invoice = self._create_invoice()
        key = uuid4()
        for _ in range(2):
            request = self._request(
                "post",
                f"/invoices/pay/{invoice.id}",
                self._payment_data(key, "100.00"),
            )
            response = self._call(invoice_pay, request, invoice.id)
            self.assertEqual(response.status_code, 302)
        with tenant_context(self.tenant):
            payment = Payment.objects.get(invoice_id=invoice.id)
            self.assertEqual(payment.idempotency_key, str(key))
            self.assertEqual(Payment.objects.count(), 1)
            invoice.refresh_from_db()
            self.assertEqual(invoice.status, "paid")
            self.assertEqual(invoice.paid_amount, Decimal("100.00"))
            self.assertEqual(JournalEntry.objects.count(), 2)
            receipt = JournalEntry.objects.get(
                entry_number=f"PAY-{payment.payment_number}"
            )
            lines = list(JournalEntryLine.objects.filter(journal_entry_id=receipt.id))
            self.assertEqual(
                sum(line.amount for line in lines if line.entry_type == "debit"),
                Decimal("100.00"),
            )
            self.assertEqual(
                sum(line.amount for line in lines if line.entry_type == "credit"),
                Decimal("100.00"),
            )

    def test_payment_key_reuse_with_different_amount_is_rejected(self):
        invoice = self._create_invoice(status="sent")
        key = uuid4()
        first = self._request(
            "post",
            f"/invoices/pay/{invoice.id}",
            self._payment_data(key, "40.00"),
        )
        self.assertEqual(self._call(invoice_pay, first, invoice.id).status_code, 302)
        second = self._request(
            "post",
            f"/invoices/pay/{invoice.id}",
            self._payment_data(key, "30.00"),
        )
        self.assertEqual(self._call(invoice_pay, second, invoice.id).status_code, 302)
        self.assertIn("different payment", self._message_text(second))
        with tenant_context(self.tenant):
            self.assertEqual(Payment.objects.filter(invoice_id=invoice.id).count(), 1)
            invoice.refresh_from_db()
            self.assertEqual(invoice.paid_amount, Decimal("40.00"))

    def test_fresh_balance_overpayment_is_rejected(self):
        invoice = self._create_invoice(status="sent")
        first = self._request(
            "post",
            f"/invoices/pay/{invoice.id}",
            self._payment_data(uuid4(), "60.00"),
        )
        self.assertEqual(self._call(invoice_pay, first, invoice.id).status_code, 302)
        second = self._request(
            "post",
            f"/invoices/pay/{invoice.id}",
            self._payment_data(uuid4(), "50.00"),
        )
        response = self._call(invoice_pay, second, invoice.id)
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "Amount cannot exceed the current balance due of 40.00."
        )
        with tenant_context(self.tenant):
            self.assertEqual(Payment.objects.filter(invoice_id=invoice.id).count(), 1)
            invoice.refresh_from_db()
            self.assertEqual(invoice.status, "partial")
            self.assertEqual(invoice.paid_amount, Decimal("60.00"))

    def test_payment_accounting_failure_rolls_back_document_and_status(self):
        invoice = self._create_invoice()
        with tenant_context(self.tenant):
            self.cash.delete()
        request = self._request(
            "post",
            f"/invoices/pay/{invoice.id}",
            self._payment_data(uuid4(), "40.00"),
        )
        response = self._call(invoice_pay, request, invoice.id)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Payment was not recorded", self._message_text(request))
        with tenant_context(self.tenant):
            self.assertEqual(Payment.objects.count(), 0)
            self.assertEqual(JournalEntry.objects.count(), 0)
            invoice.refresh_from_db()
            self.assertEqual(invoice.status, "draft")
            self.assertEqual(invoice.paid_amount, Decimal("0.00"))

    def test_quote_conversion_retry_creates_one_invoice_and_one_journal(self):
        quote = self._create_quote()
        for _ in range(2):
            request = self._request("post", f"/sales/quotes/convert/{quote.id}")
            response = self._call(quote_convert, request, quote.id)
            self.assertEqual(response.status_code, 302)
        with tenant_context(self.tenant):
            invoice = Invoice.objects.get(quote_id=quote.id)
            self.assertEqual(Invoice.objects.count(), 1)
            self.assertEqual(InvoiceItem.objects.filter(invoice_id=invoice.id).count(), 1)
            self.assertEqual(
                JournalEntry.objects.filter(
                    entry_number=f"INV-{invoice.invoice_number}"
                ).count(),
                1,
            )
            quote.refresh_from_db()
            self.assertEqual(quote.status, "converted")
            self.assertEqual(quote.converted_to_invoice, invoice.id)

    def test_quote_conversion_mapping_failure_rolls_back_creation(self):
        quote = self._create_quote()
        with tenant_context(self.tenant):
            self.revenue.delete()
        request = self._request("post", f"/sales/quotes/convert/{quote.id}")
        response = self._call(quote_convert, request, quote.id)
        self.assertEqual(response.status_code, 302)
        self.assertIn("accounting could not be posted", self._message_text(request))
        with tenant_context(self.tenant):
            self.assertEqual(Invoice.objects.count(), 0)
            self.assertEqual(JournalEntry.objects.count(), 0)
            quote.refresh_from_db()
            self.assertEqual(quote.status, "approved")
            self.assertIsNone(quote.converted_to_invoice)

    def test_terminal_quote_edit_and_approval_are_rejected(self):
        for status in ("converted", "rejected", "expired"):
            with self.subTest(status=status):
                quote = self._create_quote(status=status)
                edit_request = self._request(
                    "post",
                    f"/sales/quotes/edit/{quote.id}",
                    self._quote_data(status="draft", initial_forms=1),
                )
                self.assertEqual(
                    self._call(quote_edit, edit_request, quote.id).status_code, 302
                )
                approve_request = self._request(
                    "post", f"/sales/quotes/approve/{quote.id}"
                )
                self.assertEqual(
                    self._call(quote_approve, approve_request, quote.id).status_code,
                    302,
                )
                with tenant_context(self.tenant):
                    quote.refresh_from_db()
                    self.assertEqual(quote.status, status)
                    self.assertIsNone(quote.approved_at)
