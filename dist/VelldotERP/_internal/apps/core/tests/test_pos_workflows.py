import re
import secrets
from decimal import Decimal
from unittest.mock import patch
from uuid import UUID, uuid4

from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.db import SessionStore
from django.db import connection
from django.test import RequestFactory, TestCase
from django.utils import timezone

from apps.accounts.services import AccountingError
from apps.core.models import (
    ChartOfAccount,
    Client,
    JournalEntry,
    JournalEntryLine,
    Product,
    StockMovement,
    User,
)
from apps.core.permissions import clear_access_cache
from apps.core.services import save_company_settings
from apps.core.tenancy import tenant_context
from apps.pos.accounting import account_mapping, validate_mapping
from apps.pos.models import (
    PosPaymentMethod,
    PosRefund,
    PosSale,
    PosSession,
    PosSessionOperator,
)
from apps.pos.services import (
    PosError,
    close_session,
    create_refund,
    create_sale,
    open_session,
    void_sale,
)
from apps.pos.views import sale_refund
from apps.saas.models import Tenant, TenantMembership
from apps.settings_center.forms import PosPaymentMethodForm


ZERO = Decimal("0.00")
CENT = Decimal("0.01")


class PosWorkflowTests(TestCase):
    @classmethod
    def setUpClass(cls):
        # The refund migration is maintained outside this task. Align only the
        # isolated test schema with the runtime model.
        cls._added_schema = []
        with connection.cursor() as cursor:
            columns = {
                row.name
                for row in connection.introspection.get_table_description(
                    cursor, PosRefund._meta.db_table
                )
            }
            constraints = connection.introspection.get_constraints(
                cursor, PosRefund._meta.db_table
            )
        if "idempotency_key" not in columns:
            field = PosRefund._meta.get_field("idempotency_key")
            with connection.schema_editor() as editor:
                editor.add_field(PosRefund, field)
            cls._added_schema.append(("field", PosRefund, field))
            # SQLite may rebuild the table with the model's constraints while
            # adding the field, so inspect again before creating the index.
            with connection.cursor() as cursor:
                constraints = connection.introspection.get_constraints(
                    cursor, PosRefund._meta.db_table
                )
        unique = next(
            constraint
            for constraint in PosRefund._meta.constraints
            if constraint.name == "uniq_pos_refund_idempotency_key"
        )
        if unique.name not in constraints:
            with connection.schema_editor() as editor:
                editor.add_constraint(PosRefund, unique)
            cls._added_schema.append(("constraint", PosRefund, unique))
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        if connection.vendor == "sqlite":
            with connection.cursor() as cursor:
                if any(kind == "field" for kind, _, _ in cls._added_schema):
                    cursor.execute(
                        'DROP INDEX IF EXISTS "uniq_pos_refund_idempotency_key"'
                    )
                for kind, model, item in cls._added_schema:
                    if kind == "constraint":
                        cursor.execute(f'DROP INDEX IF EXISTS "{item.name}"')
                for kind, model, item in cls._added_schema:
                    if kind == "field":
                        cursor.execute(
                            f'ALTER TABLE "{model._meta.db_table}" '
                            f'DROP COLUMN "{item.column}"'
                        )
        else:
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
            company_name="POS Workflow Workspace",
            slug="pos-workflow-workspace",
            admin_email="pos-owner@example.com",
        )
        cls.user = User.objects.create_user(
            email="pos@example.com",
            username="pos-owner",
            password=cls.password,
        )
        cls.membership = TenantMembership.objects.create(
            tenant=cls.tenant,
            user=cls.user,
            role="owner",
            status="active",
        )
        with tenant_context(cls.tenant):
            save_company_settings(
                {
                    "etims_enabled": "false",
                    "pos_operator_idle_minutes": "0",
                    "pos_max_discount_percent": "100",
                    "pos_refund_window_days": "0",
                    "invoice_due_days": "30",
                    "pos_sales_account": "4000",
                    "pos_vat_account": "2100",
                    "pos_receivable_account": "1100",
                    "pos_refund_account": "4000",
                    "pos_cash_account": "1000",
                }
            )
            cls.customer = Client.objects.create(
                client_code="CLI-POS-001",
                company_name="POS Customer",
                email="customer@example.com",
            )
            cls.product = Product.objects.create(
                product_code="PRD-POS-001",
                sku="SKU-POS-001",
                name="Workflow Widget",
                unit="pcs",
                unit_price=Decimal("100.00"),
                tax_rate=Decimal("16.00"),
                current_stock=Decimal("10.00"),
                stock=10,
                status="active",
            )
            now = timezone.now()
            cls.accounts = {}
            for code, name, account_type, normal_balance in (
                ("1000", "Cash", "asset", "debit"),
                ("1100", "Accounts Receivable", "asset", "debit"),
                ("1200", "M-Pesa Clearing", "asset", "debit"),
                ("2100", "Output VAT", "liability", "credit"),
                ("4000", "Sales Revenue", "revenue", "credit"),
            ):
                cls.accounts[code] = ChartOfAccount.objects.create(
                    account_code=code,
                    account_name=name,
                    account_type=account_type,
                    normal_balance=normal_balance,
                    current_balance=ZERO,
                    created_by=cls.user.id,
                    created_at=now,
                )
            cls.cash = cls.accounts["1000"]
            cls.receivable = cls.accounts["1100"]
            cls.mpesa_account = cls.accounts["1200"]
            cls.vat = cls.accounts["2100"]
            cls.sales = cls.accounts["4000"]
            cls.cash_method = PosPaymentMethod.objects.create(
                code="cash",
                label="Cash",
                is_cash=True,
                enabled=True,
                sort_order=10,
            )
            cls.mpesa_method = PosPaymentMethod.objects.create(
                code="m-pesa",
                label="M-Pesa",
                is_cash=False,
                is_credit=False,
                requires_reference=True,
                enabled=True,
                account_code="1200",
                sort_order=20,
            )
            cls.credit_method = PosPaymentMethod.objects.create(
                code="credit",
                label="On Account",
                is_credit=True,
                enabled=True,
                sort_order=30,
            )

    def setUp(self):
        tenant_scope = tenant_context(self.tenant)
        tenant_scope.__enter__()
        self.addCleanup(tenant_scope.__exit__, None, None, None)
        clear_access_cache(self.user)
        self.factory = RequestFactory()
        queue_patcher = patch("apps.pos.services._queue")
        self.mock_queue = queue_patcher.start()
        self.addCleanup(queue_patcher.stop)

    def _session(self, terminal="Main Terminal", *, opened_by=None, status="open"):
        opener = self.user.id if opened_by is None else opened_by
        with tenant_context(self.tenant):
            session = PosSession.objects.create(
                session_number=f"SES-{uuid4().hex[:12]}",
                terminal_name=terminal,
                opened_by=opener,
                opening_float=ZERO,
                status=status,
            )
            PosSessionOperator.objects.create(
                session=session,
                user_id=opener,
                joined_at=timezone.now(),
                last_seen_at=timezone.now(),
                joined_by=opener,
            )
        return session

    def _sale(
        self,
        session=None,
        *,
        reference=None,
        quantity=Decimal("1.00"),
        items=None,
        amount=None,
        discount=ZERO,
        client=None,
        method="cash",
        payment_reference="",
    ):
        session = session or self._session()
        reference = reference or f"TEST-{uuid4().hex[:12]}"
        if items is None:
            items = [{"product_id": self.product.id, "quantity": quantity}]
        if amount is None:
            total_quantity = sum(
                (Decimal(str(row["quantity"])) for row in items), ZERO
            )
            subtotal = money(total_quantity * Decimal("100.00"))
            taxable = subtotal - Decimal(str(discount))
            amount = money(taxable + money(taxable * Decimal("0.16")))
        with tenant_context(self.tenant):
            return create_sale(
                session=session,
                cashier_id=self.user.id,
                items=items,
                payments=[
                    {
                        "method": method,
                        "amount": amount,
                        "reference": payment_reference,
                    }
                ],
                discount=discount,
                client=client,
                client_reference=reference,
            )

    def _refund(
        self,
        sale,
        *,
        session=None,
        key=None,
        items=None,
        method="cash",
        reference="",
    ):
        session = session or sale.session
        key = key or f"REFUND-{uuid4().hex[:12]}"
        with tenant_context(self.tenant):
            if items is None:
                sale_item = sale.items.order_by("pk").first()
                items = [
                    {
                        "sale_item_id": sale_item.id,
                        "quantity": Decimal("1.00"),
                        "restock": True,
                    }
                ]
            return create_refund(
                sale=sale,
                session=session,
                items=items,
                method=method,
                reference=reference,
                reason="Customer return",
                user_id=self.user.id,
                idempotency_key=key,
            )

    def _balances(self):
        with tenant_context(self.tenant):
            for account in self.accounts.values():
                account.refresh_from_db()
            return {code: account.current_balance for code, account in self.accounts.items()}

    def _assert_entry_balanced(self, entry_number):
        with tenant_context(self.tenant):
            entry = JournalEntry.objects.get(entry_number=entry_number)
            lines = list(JournalEntryLine.objects.filter(journal_entry_id=entry.id))
            debit = sum(
                (line.amount for line in lines if line.entry_type == "debit"), ZERO
            )
            credit = sum(
                (line.amount for line in lines if line.entry_type == "credit"), ZERO
            )
            self.assertEqual(debit, credit)
            self.assertGreater(debit, ZERO)
            return entry

    def _request(self, method, path):
        request = getattr(self.factory, method)(path)
        request.user = self.user
        request.tenant = self.tenant
        request.membership = self.membership
        request.enabled_module_codes = {"SORA_POS"}
        request.session = SessionStore()
        request._messages = FallbackStorage(request)
        return request

    def test_checkout_requires_nonblank_client_reference(self):
        session = self._session()
        with tenant_context(self.tenant):
            with self.assertRaisesRegex(PosError, "client reference is required"):
                create_sale(
                    session=session,
                    cashier_id=self.user.id,
                    items=[{"product_id": self.product.id, "quantity": "1"}],
                    payments=[{"method": "cash", "amount": "116.00"}],
                    client_reference="   ",
                )
            self.assertEqual(PosSale.objects.count(), 0)
            self.assertEqual(StockMovement.objects.count(), 0)
            self.assertEqual(JournalEntry.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("10.00"))

    def test_checkout_reference_retry_is_idempotent_for_aggregated_cart(self):
        session = self._session()
        first = self._sale(
            session,
            reference="DUP-CART",
            items=[
                {"product_id": self.product.id, "quantity": "0.50"},
                {"product_id": self.product.id, "quantity": "1.50"},
            ],
            amount=Decimal("232.00"),
        )
        retry = self._sale(
            session,
            reference="DUP-CART",
            items=[{"product_id": self.product.id, "quantity": "2.00"}],
            amount=Decimal("232.00"),
        )
        self.assertEqual(retry.pk, first.pk)
        with tenant_context(self.tenant):
            self.assertEqual(PosSale.objects.count(), 1)
            self.assertEqual(first.items.count(), 1)
            self.assertEqual(first.payments.count(), 1)
            self.assertEqual(
                StockMovement.objects.filter(reference_type="pos_sale").count(), 1
            )
            self.assertEqual(JournalEntry.objects.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("8.00"))
        self.assertEqual(self._balances()["1000"], Decimal("232.00"))

    def test_checkout_reference_rejects_different_tender_payload(self):
        session = self._session()
        first = self._sale(
            session,
            reference="DUP-TENDER",
            method="m-pesa",
            payment_reference="MPESA-ONE",
        )
        with tenant_context(self.tenant):
            with self.assertRaisesRegex(PosError, "different checkout"):
                self._sale(
                    session,
                    reference="DUP-TENDER",
                    method="m-pesa",
                    payment_reference="MPESA-TWO",
                )
            self.assertEqual(PosSale.objects.count(), 1)
            self.assertEqual(PosSale.objects.get(pk=first.pk).payments.count(), 1)
            self.assertEqual(JournalEntry.objects.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("9.00"))

    def test_checkout_reference_cannot_move_to_another_session(self):
        first_session = self._session("First Till")
        self._sale(first_session, reference="ONE-SESSION")
        second_session = self._session("Second Till")
        with tenant_context(self.tenant):
            with self.assertRaisesRegex(PosError, "different checkout"):
                self._sale(second_session, reference="ONE-SESSION")
            self.assertEqual(PosSale.objects.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("9.00"))

    def test_stale_closed_session_rejects_new_sale_but_allows_matching_retry(self):
        session = self._session()
        sale = self._sale(session, reference="CLOSED-RETRY", quantity=Decimal("2.00"))
        with tenant_context(self.tenant):
            close_session(
                session,
                user_id=self.user.id,
                counted_cash=Decimal("232.00"),
            )
            retry = self._sale(
                session,
                reference="CLOSED-RETRY",
                quantity=Decimal("2.00"),
            )
            self.assertEqual(retry.pk, sale.pk)
            with self.assertRaisesRegex(PosError, "session is closed"):
                self._sale(session, reference="NEW-AFTER-CLOSE")
            self.assertEqual(PosSale.objects.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("8.00"))

    def test_refund_duplicate_lines_are_aggregated(self):
        sale = self._sale(quantity=Decimal("2.00"))
        sale_item = sale.items.get()
        refund = self._refund(
            sale,
            items=[
                {
                    "sale_item_id": sale_item.id,
                    "quantity": Decimal("0.25"),
                    "restock": True,
                },
                {
                    "sale_item_id": sale_item.id,
                    "quantity": Decimal("0.75"),
                    "restock": True,
                },
            ],
        )
        self.assertEqual(refund.items.count(), 1)
        self.assertEqual(refund.items.get().quantity, Decimal("1.00"))
        self.assertEqual(refund.total_amount, Decimal("116.00"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("9.00"))
        sale.refresh_from_db()
        self.assertEqual(sale.refunded_amount, Decimal("116.00"))

    def test_refund_duplicate_lines_over_remaining_quantity_are_rejected(self):
        sale = self._sale(quantity=Decimal("2.00"))
        sale_item = sale.items.get()
        with tenant_context(self.tenant):
            with self.assertRaisesRegex(PosError, "Only 2.00"):
                self._refund(
                    sale,
                    items=[
                        {
                            "sale_item_id": sale_item.id,
                            "quantity": Decimal("1.50"),
                            "restock": True,
                        },
                        {
                            "sale_item_id": sale_item.id,
                            "quantity": Decimal("1.00"),
                            "restock": True,
                        },
                    ],
                )
            self.assertEqual(PosRefund.objects.count(), 0)
            self.assertEqual(JournalEntry.objects.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("8.00"))
        sale.refresh_from_db()
        self.assertEqual(sale.refunded_amount, ZERO)

    def test_refund_retry_is_idempotent_after_full_refund(self):
        sale = self._sale()
        sale_item = sale.items.get()
        key = "REFUND-RETRY"
        items = [
            {
                "sale_item_id": sale_item.id,
                "quantity": Decimal("1.00"),
                "restock": True,
            }
        ]
        first = self._refund(sale, key=key, items=items)
        retry = self._refund(sale, key=key, items=items)
        self.assertEqual(retry.pk, first.pk)
        with tenant_context(self.tenant):
            self.assertEqual(PosRefund.objects.count(), 1)
            self.assertEqual(first.items.count(), 1)
            self.assertEqual(
                StockMovement.objects.filter(reference_type="pos_refund").count(), 1
            )
            self.assertEqual(JournalEntry.objects.count(), 2)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("10.00"))
        sale.refresh_from_db()
        self.assertEqual(sale.refunded_amount, Decimal("116.00"))
        self.assertEqual(self._balances()["1000"], ZERO)

    def test_refund_key_reuse_for_other_sale_or_session_is_rejected(self):
        session = self._session()
        first_sale = self._sale(session, reference="FIRST-SALE")
        key = "ONE-REFUND-KEY"
        self._refund(first_sale, session=session, key=key)
        second_sale = self._sale(session, reference="SECOND-SALE")
        other_session = self._session("Other Till")
        with tenant_context(self.tenant):
            with self.assertRaisesRegex(PosError, "different sale or session"):
                self._refund(second_sale, session=session, key=key)
            with self.assertRaisesRegex(PosError, "different sale or session"):
                self._refund(first_sale, session=other_session, key=key)
            self.assertEqual(PosRefund.objects.count(), 1)
            self.assertEqual(JournalEntry.objects.count(), 3)

    def test_refund_rechecks_closed_session_under_lock(self):
        session = self._session()
        sale = self._sale(session)
        with tenant_context(self.tenant):
            close_session(
                session,
                user_id=self.user.id,
                counted_cash=Decimal("116.00"),
            )
            with self.assertRaisesRegex(PosError, "Open a till session"):
                self._refund(sale, session=session, key="CLOSED-REFUND")
            self.assertEqual(PosRefund.objects.count(), 0)
            self.assertEqual(JournalEntry.objects.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("9.00"))
        sale.refresh_from_db()
        self.assertEqual(sale.refunded_amount, ZERO)

    def test_void_retry_does_not_double_restock_or_repost(self):
        sale = self._sale(quantity=Decimal("2.00"))
        with tenant_context(self.tenant):
            void_sale(sale, self.user.id, reason="Duplicate checkout")
            with self.assertRaisesRegex(PosError, "already been voided"):
                void_sale(sale, self.user.id, reason="Retry")
            sale.refresh_from_db()
            self.assertEqual(sale.status, "voided")
            movements = StockMovement.objects.filter(
                reference_type="pos_void", reference_id=sale.id
            )
            self.assertEqual(movements.count(), 1)
            self.assertEqual(movements.get().quantity, Decimal("2.00"))
            self.assertEqual(JournalEntry.objects.count(), 2)
            self._assert_entry_balanced(f"POS-{sale.sale_number}")
            self._assert_entry_balanced(f"POSV-{sale.sale_number}")
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("10.00"))
        balances = self._balances()
        self.assertEqual(balances["1000"], ZERO)
        self.assertEqual(balances["4000"], ZERO)
        self.assertEqual(balances["2100"], ZERO)

    def test_missing_non_cash_tender_mapping_rolls_back_sale(self):
        session = self._session()
        with tenant_context(self.tenant):
            self.mpesa_method.account_code = ""
            self.mpesa_method.save(update_fields=["account_code"])
            with self.assertRaisesRegex(AccountingError, "requires an account code"):
                self._sale(
                    session,
                    method="m-pesa",
                    payment_reference="MPESA-NO-MAPPING",
                )
            self.assertEqual(PosSale.objects.count(), 0)
            self.assertEqual(StockMovement.objects.count(), 0)
            self.assertEqual(JournalEntry.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("10.00"))
        self.assertEqual(self._balances()["1000"], ZERO)

    def test_inactive_cash_mapping_rolls_back_refund(self):
        sale = self._sale()
        with tenant_context(self.tenant):
            self.cash.status = "inactive"
            self.cash.save(update_fields=["status"])
            before = self._balances()
            with self.assertRaisesRegex(AccountingError, "Missing or inactive"):
                self._refund(sale, key="INACTIVE-REFUND")
            self.assertEqual(PosRefund.objects.count(), 0)
            self.assertEqual(JournalEntry.objects.count(), 1)
            sale.refresh_from_db()
            self.assertEqual(sale.refunded_amount, ZERO)
            self.assertEqual(self._balances(), before)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("9.00"))

    def test_inactive_cash_mapping_rolls_back_void(self):
        sale = self._sale()
        with tenant_context(self.tenant):
            self.cash.status = "inactive"
            self.cash.save(update_fields=["status"])
            before = self._balances()
            with self.assertRaisesRegex(AccountingError, "Missing or inactive"):
                void_sale(sale, self.user.id, reason="Mapping failure")
            sale.refresh_from_db()
            self.assertEqual(sale.status, "completed")
            self.assertEqual(
                StockMovement.objects.filter(reference_type="pos_void").count(), 0
            )
            self.assertEqual(JournalEntry.objects.count(), 1)
            self.assertEqual(self._balances(), before)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("9.00"))

    def test_pos_sale_and_refund_journals_update_balances_atomically(self):
        sale = self._sale(quantity=Decimal("2.00"))
        self._assert_entry_balanced(f"POS-{sale.sale_number}")
        balances = self._balances()
        self.assertEqual(balances["1000"], Decimal("232.00"))
        self.assertEqual(balances["4000"], Decimal("-200.00"))
        self.assertEqual(balances["2100"], Decimal("-32.00"))

        sale_item = sale.items.get()
        refund = self._refund(
            sale,
            items=[
                {
                    "sale_item_id": sale_item.id,
                    "quantity": Decimal("1.00"),
                    "restock": True,
                }
            ],
        )
        self._assert_entry_balanced(f"POSR-{refund.refund_number}")
        balances = self._balances()
        self.assertEqual(balances["1000"], Decimal("116.00"))
        self.assertEqual(balances["4000"], Decimal("-100.00"))
        self.assertEqual(balances["2100"], Decimal("-16.00"))
        with tenant_context(self.tenant):
            self.assertEqual(JournalEntry.objects.count(), 2)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, Decimal("9.00"))
        sale.refresh_from_db()
        self.assertEqual(sale.refunded_amount, Decimal("116.00"))

    def test_open_session_rechecks_duplicate_open_sessions(self):
        with tenant_context(self.tenant):
            open_session(
                terminal_name="Front Till",
                opening_float=ZERO,
                notes="",
                user_id=self.user.id,
            )
            with self.assertRaisesRegex(PosError, "already have an open session"):
                open_session(
                    terminal_name="Back Till",
                    opening_float=ZERO,
                    notes="",
                    user_id=self.user.id,
                )
            other_user = User.objects.create_user(
                email="other-pos@example.com",
                username="other-pos",
                password=self.password,
            )
            with self.assertRaisesRegex(PosError, "already has an open session"):
                open_session(
                    terminal_name="Front Till",
                    opening_float=ZERO,
                    notes="",
                    user_id=other_user.id,
                )
            self.assertEqual(PosSession.objects.filter(status="open").count(), 1)

    def test_settings_reject_blank_enabled_non_cash_mapping(self):
        with tenant_context(self.tenant):
            self.mpesa_method.account_code = ""
            self.mpesa_method.save(update_fields=["account_code"])
            errors = validate_mapping(account_mapping())
            self.assertTrue(
                any("non-cash account code required" in error for error in errors)
            )
            form = PosPaymentMethodForm(
                data={
                    "code": "test-wallet",
                    "label": "Test Wallet",
                    "etims_code": "06",
                    "is_cash": "",
                    "is_credit": "",
                    "requires_reference": "on",
                    "enabled": "on",
                    "sort_order": "40",
                    "account_code": "",
                },
                is_new=True,
            )
            self.assertFalse(form.is_valid())
            self.assertIn(
                "requires a GL account code", str(form.errors["account_code"])
            )
            cash_form = PosPaymentMethodForm(
                data={
                    "code": "test-cash",
                    "label": "Test Cash",
                    "etims_code": "01",
                    "is_cash": "on",
                    "is_credit": "",
                    "requires_reference": "",
                    "enabled": "on",
                    "sort_order": "50",
                    "account_code": "",
                },
                is_new=True,
            )
            self.assertTrue(cash_form.is_valid(), cash_form.errors)

    def test_refund_form_renders_required_hidden_uuid(self):
        sale = self._sale()
        request = self._request("get", f"/pos/sales/{sale.id}/refund")
        with tenant_context(self.tenant):
            response = sale_refund(request, sale.id)
        self.assertEqual(response.status_code, 200)
        hidden = re.search(
            r'<input\b[^>]*\bname="idempotency_key"[^>]*>',
            response.content.decode(),
        )
        self.assertIsNotNone(hidden)
        self.assertIn("required", hidden.group(0))
        value = re.search(r'\bvalue="([^"]+)"', hidden.group(0))
        self.assertIsNotNone(value)
        self.assertEqual(UUID(value.group(1)).version, 4)


def money(value):
    return (value or ZERO).quantize(CENT)
