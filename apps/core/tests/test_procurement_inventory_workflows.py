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

from apps.core.models import (
    ChartOfAccount,
    GoodsReceipt,
    GoodsReceiptItem,
    JournalEntry,
    JournalEntryLine,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    StockAdjustment,
    StockAdjustmentItem,
    StockMovement,
    StockTransfer,
    StockTransferItem,
    SupplierBill,
    SupplierPayment,
    User,
    Vendor,
)
from apps.core.permissions import clear_access_cache
from apps.core.tenancy import tenant_context
from apps.inventory.forms import ProductForm
from apps.inventory.views import (
    product_create,
    product_edit,
    stock_adjustment_approve,
    stock_adjustment_create,
    stock_transfer_complete,
)
from apps.purchasing.forms import GoodsReceiptForm, SupplierPaymentForm
from apps.purchasing.views import (
    goods_receipt_create,
    supplier_bill_approve,
    supplier_bill_create,
    supplier_payment_create,
)
from apps.saas.models import Tenant, TenantMembership


ZERO = Decimal("0.00")


class ProcurementInventoryWorkflowTests(TestCase):
    @classmethod
    def setUpClass(cls):
        # Runtime models contain the idempotency fields while the migration that
        # adds them is maintained separately. Align only the isolated test DB.
        cls._added_schema = []
        for model in (GoodsReceipt, SupplierPayment):
            with connection.cursor() as cursor:
                columns = {
                    row.name
                    for row in connection.introspection.get_table_description(
                        cursor, model._meta.db_table
                    )
                }
                constraints = connection.introspection.get_constraints(
                    cursor, model._meta.db_table
                )
            with connection.schema_editor() as editor:
                if "idempotency_key" not in columns:
                    field = model._meta.get_field("idempotency_key")
                    editor.add_field(model, field)
                    cls._added_schema.append(("field", model, field))
                unique = next(
                    constraint
                    for constraint in model._meta.constraints
                    if "idempotency" in constraint.name
                )
                if unique.name not in constraints:
                    editor.add_constraint(model, unique)
                    cls._added_schema.append(("constraint", model, unique))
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
            company_name="Procurement Inventory Workspace",
            slug="procurement-inventory-workspace",
            admin_email="owner@example.com",
        )
        cls.user = User.objects.create_user(
            email="workflows@example.com",
            username="workflow-owner",
            password=cls.password,
        )
        cls.membership = TenantMembership.objects.create(
            tenant=cls.tenant,
            user=cls.user,
            role="owner",
            status="active",
        )
        with tenant_context(cls.tenant):
            cls.vendor = Vendor.objects.create(
                vendor_code="VEN-WF-001",
                company_name="Workflow Supplier",
                email="supplier@example.com",
                status="active",
            )
            cls.product = Product.objects.create(
                product_code="PRD-WF-001",
                sku="SKU-WF-001",
                name="Workflow Widget",
                unit="pcs",
                unit_price=Decimal("100.00"),
                cost_price=Decimal("60.00"),
                current_stock=Decimal("5.00"),
                stock=5,
                status="active",
            )
            now = timezone.now()
            cls.po = PurchaseOrder.objects.create(
                po_number="PO-WF-001",
                vendor_id=cls.vendor.id,
                order_date=date.today(),
                status="confirmed",
                subtotal=Decimal("1000.00"),
                tax_amount=ZERO,
                total_amount=Decimal("1000.00"),
                created_by=cls.user.id,
                created_at=now,
            )
            cls.po_item = PurchaseOrderItem.objects.create(
                purchase_order_id=cls.po.id,
                product_id=cls.product.id,
                product_name=cls.product.name,
                quantity=Decimal("10.00"),
                unit_price=Decimal("100.00"),
                discount=ZERO,
                tax_rate=ZERO,
                tax_amount=ZERO,
                total=Decimal("1000.00"),
                received_quantity=ZERO,
                created_at=now,
            )
            account_specs = [
                ("1000", "Cash", "asset", "debit"),
                ("2000", "Accounts Payable", "liability", "credit"),
                ("2100", "Input VAT", "liability", "credit"),
                ("5000", "Purchases", "expense", "debit"),
            ]
            cls.accounts = {}
            for code, name, account_type, normal_balance in account_specs:
                cls.accounts[code] = ChartOfAccount.objects.create(
                    account_code=code,
                    account_name=name,
                    account_type=account_type,
                    normal_balance=normal_balance,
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

    def _formset_data(self, prefix, rows):
        data = {
            f"{prefix}-TOTAL_FORMS": str(len(rows)),
            f"{prefix}-INITIAL_FORMS": "0",
            f"{prefix}-MIN_NUM_FORMS": "0",
            f"{prefix}-MAX_NUM_FORMS": "1000",
        }
        for index, row in enumerate(rows):
            for field, value in row.items():
                data[f"{prefix}-{index}-{field}"] = value
        return data

    def _grn_data(self, key=None, po=None, rows=None):
        rows = rows or [(self.po_item.id, "4", "3", "1", "Damaged")]
        return {
            "purchase_order_id": str((po or self.po).id),
            "idempotency_key": key or uuid4().hex,
            "receipt_date": date.today().isoformat(),
            "invoice_number": "SUPPLIER-INVOICE",
            "delivery_note": "DELIVERY-NOTE",
            "notes": "Workflow receipt",
            "po_item_id": [str(row[0]) for row in rows],
            "quantity_received": [row[1] for row in rows],
            "quantity_accepted": [row[2] for row in rows],
            "quantity_rejected": [row[3] for row in rows],
            "rejection_reason": [row[4] for row in rows],
        }

    def _bill_data(self, *, bill_number=""):
        return {
            "vendor": self.vendor.id,
            "bill_number": bill_number,
            "bill_date": date.today().isoformat(),
            "due_date": (date.today() + timedelta(days=30)).isoformat(),
            "reference": "WORKFLOW-BILL",
            "notes": "Workflow supplier bill",
            **self._formset_data(
                "items",
                [
                    {
                        "product": self.product.id,
                        "description": "Workflow bill line",
                        "quantity": "1",
                        "unit_price": "100.00",
                        "discount": "0",
                        "tax_rate": "16",
                    }
                ],
            ),
        }

    def _payment_data(self, key=None, amount="40.00", bill=None, method="cash"):
        return {
            "vendor": self.vendor.id,
            "supplier_bill": str(bill.id) if bill else "",
            "idempotency_key": key or uuid4().hex,
            "payment_date": date.today().isoformat(),
            "amount": amount,
            "payment_method": method,
            "bank_account": "",
            "reference": "WORKFLOW-PAYMENT",
            "notes": "Workflow payment",
        }

    def _product_data(self, **overrides):
        data = {
            "product_code": "PRD-WF-NEW",
            "barcode": "",
            "name": "New Workflow Product",
            "description": "Created by workflow test",
            "category": "",
            "unit": "pcs",
            "type": "product",
            "unit_price": "100.00",
            "cost_price": "60.00",
            "current_stock": "10.00",
            "minimum_stock": "1",
            "maximum_stock": "50",
            "reorder_level": "2",
            "reorder_quantity": "10",
            "tax_rate": "16",
            "status": "active",
        }
        data.update(overrides)
        return data

    def _create_bill(self, *, status="approved", paid_amount="0.00", total="100.00"):
        with tenant_context(self.tenant):
            return SupplierBill.objects.create(
                bill_number=f"BILL-WF-{uuid4().hex[:10]}",
                vendor_id=self.vendor.id,
                bill_date=date.today(),
                due_date=date.today() + timedelta(days=30),
                subtotal=Decimal(total),
                tax_amount=ZERO,
                total_amount=Decimal(total),
                paid_amount=Decimal(paid_amount),
                status=status,
                created_by=self.user.id,
                created_at=timezone.now(),
            )

    def _create_product(self, **overrides):
        values = {
            "product_code": f"PRD-WF-{uuid4().hex[:8]}",
            "sku": f"SKU-WF-{uuid4().hex[:8]}",
            "name": "Additional Product",
            "unit_price": Decimal("10.00"),
            "cost_price": Decimal("5.00"),
            "current_stock": Decimal("1.00"),
            "stock": 1,
        }
        values.update(overrides)
        with tenant_context(self.tenant):
            return Product.objects.create(**values)

    def _create_adjustment(self, adjustment_type, rows):
        with tenant_context(self.tenant):
            adjustment = StockAdjustment.objects.create(
                adjustment_number=f"ADJ-WF-{uuid4().hex[:8]}",
                adjustment_date=date.today(),
                type=adjustment_type,
                reason="count_correction",
                notes="Workflow adjustment",
                status="draft",
                created_by=self.user.id,
                created_at=timezone.now(),
            )
            for product, quantity in rows:
                StockAdjustmentItem.objects.create(
                    adjustment_id=adjustment.id,
                    product_id=product.id,
                    quantity=quantity,
                    quantity_before=ZERO,
                    quantity_after=ZERO,
                    unit_cost=product.cost_price or ZERO,
                )
            return adjustment

    def _create_transfer(self, quantity):
        with tenant_context(self.tenant):
            transfer = StockTransfer.objects.create(
                transfer_number=f"TRF-WF-{uuid4().hex[:8]}",
                from_location="Main",
                to_location="Secondary",
                transfer_date=date.today(),
                status="pending",
                created_by=self.user.id,
                created_at=timezone.now(),
            )
            StockTransferItem.objects.create(
                transfer_id=transfer.id,
                product_id=self.product.id,
                quantity=quantity,
                received_quantity=ZERO,
                unit_price=self.product.cost_price or ZERO,
            )
            return transfer

    def test_forms_generate_required_hidden_idempotency_keys(self):
        bill = self._create_bill()
        responses = []
        for path in (
            f"/purchasing/goods-receipts/create?po_id={self.po.id}",
            f"/purchasing/supplier-payments/create?bill_id={bill.id}",
        ):
            request = self._request("get", path)
            responses.append(self._call(goods_receipt_create if "goods-receipts" in path else supplier_payment_create, request))
        keys = []
        for response in responses:
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'name="idempotency_key"')
            self.assertContains(response, 'type="hidden"')
            match = re.search(
                r'<input[^>]*name="idempotency_key"[^>]*value="([^"]+)"',
                response.content.decode(),
            )
            self.assertIsNotNone(match)
            key = match.group(1)
            self.assertEqual(UUID(str(key)).version, 4)
            keys.append(key)
        self.assertNotEqual(keys[0], keys[1])
        with tenant_context(self.tenant):
            self.assertTrue(GoodsReceiptForm().fields["idempotency_key"].required)
            self.assertTrue(SupplierPaymentForm().fields["idempotency_key"].required)

    def test_goods_receipt_retry_is_idempotent_even_after_po_is_fully_received(self):
        key = uuid4().hex
        first = self._request("post", "/purchasing/goods-receipts/store", self._grn_data(key))
        self.assertEqual(self._call(goods_receipt_create, first).status_code, 302)
        with tenant_context(self.tenant):
            receipt = GoodsReceipt.objects.get(idempotency_key=key)
            receipt_id = receipt.id
            self.product.refresh_from_db()
            self.po_item.refresh_from_db()
            self.po.refresh_from_db()
            self.assertEqual(self.product.current_stock, Decimal("8.00"))
            self.assertEqual(self.po_item.received_quantity, Decimal("3.00"))
            self.assertEqual(self.po.status, "partially_received")

        retry = self._request("post", "/purchasing/goods-receipts/store", self._grn_data(key))
        self.assertEqual(self._call(goods_receipt_create, retry).status_code, 302)
        self.assertIn("already recorded", self._message_text(retry))
        with tenant_context(self.tenant):
            self.assertEqual(GoodsReceipt.objects.count(), 1)
            self.assertEqual(GoodsReceiptItem.objects.filter(goods_receipt_id=receipt_id).count(), 1)
            self.assertEqual(StockMovement.objects.filter(reference_id=receipt_id).count(), 1)
            self.product.refresh_from_db()
            self.assertEqual(self.product.current_stock, Decimal("8.00"))

        final_rows = [(self.po_item.id, "7", "7", "0", "")]
        final = self._request(
            "post",
            "/purchasing/goods-receipts/store",
            self._grn_data(uuid4().hex, rows=final_rows),
        )
        self.assertEqual(self._call(goods_receipt_create, final).status_code, 302)
        with tenant_context(self.tenant):
            self.po.refresh_from_db()
            self.product.refresh_from_db()
            self.assertEqual(self.po.status, "fully_received")
            self.assertEqual(self.product.current_stock, Decimal("15.00"))

        retry_after_full = self._request(
            "post", "/purchasing/goods-receipts/store", self._grn_data(key)
        )
        self.assertEqual(self._call(goods_receipt_create, retry_after_full).status_code, 302)
        with tenant_context(self.tenant):
            self.assertEqual(GoodsReceipt.objects.count(), 2)
            self.product.refresh_from_db()
            self.assertEqual(self.product.current_stock, Decimal("15.00"))

    def test_goods_receipt_rechecks_key_after_waiting_for_po_lock(self):
        key = uuid4().hex
        original_lock = PurchaseOrder.objects.select_for_update

        def lock_after_concurrent_receipt():
            GoodsReceipt.objects.create(
                grn_number=f"GRN-RACE-{uuid4().hex[:8]}",
                purchase_order_id=self.po.id,
                vendor_id=self.vendor.id,
                receipt_date=date.today(),
                idempotency_key=key,
                status="confirmed",
                received_by=self.user.id,
                created_at=timezone.now(),
                confirmed_at=timezone.now(),
            )
            PurchaseOrder.objects.filter(pk=self.po.id).update(
                status="fully_received"
            )
            return original_lock()

        with patch(
            "apps.purchasing.views.PurchaseOrder.objects.select_for_update",
            side_effect=lock_after_concurrent_receipt,
        ):
            request = self._request(
                "post", "/purchasing/goods-receipts/store", self._grn_data(key)
            )
            response = self._call(goods_receipt_create, request)
        self.assertEqual(response.status_code, 302)
        self.assertIn("already recorded", self._message_text(request))
        with tenant_context(self.tenant):
            self.assertEqual(GoodsReceipt.objects.count(), 1)
            self.assertEqual(StockMovement.objects.count(), 0)

    def test_goods_receipt_missing_key_and_cross_po_key_reuse_fail_safely(self):
        missing = self._grn_data()
        missing.pop("idempotency_key")
        request = self._request("post", "/purchasing/goods-receipts/store", missing)
        self.assertEqual(self._call(goods_receipt_create, request).status_code, 200)
        with tenant_context(self.tenant):
            self.assertEqual(GoodsReceipt.objects.count(), 0)
            self.product.refresh_from_db()
            self.assertEqual(self.product.current_stock, Decimal("5.00"))

        key = uuid4().hex
        first = self._request("post", "/purchasing/goods-receipts/store", self._grn_data(key))
        self.assertEqual(self._call(goods_receipt_create, first).status_code, 302)
        with tenant_context(self.tenant):
            other_po = PurchaseOrder.objects.create(
                po_number=f"PO-WF-{uuid4().hex[:8]}",
                vendor_id=self.vendor.id,
                order_date=date.today(),
                status="confirmed",
                subtotal=Decimal("10.00"),
                tax_amount=ZERO,
                total_amount=Decimal("10.00"),
                created_by=self.user.id,
                created_at=timezone.now(),
            )
            other_item = PurchaseOrderItem.objects.create(
                purchase_order_id=other_po.id,
                product_id=self.product.id,
                product_name=self.product.name,
                quantity=Decimal("1.00"),
                unit_price=Decimal("10.00"),
                total=Decimal("10.00"),
                received_quantity=ZERO,
                created_at=timezone.now(),
            )
        rows = [(other_item.id, "1", "1", "0", "")]
        conflict = self._request(
            "post",
            "/purchasing/goods-receipts/store",
            self._grn_data(key, po=other_po, rows=rows),
        )
        self.assertEqual(self._call(goods_receipt_create, conflict).status_code, 200)
        self.assertIn("another purchase order", self._message_text(conflict))
        with tenant_context(self.tenant):
            self.assertEqual(GoodsReceipt.objects.count(), 1)
            self.product.refresh_from_db()
            self.assertEqual(self.product.current_stock, Decimal("8.00"))

    def test_duplicate_goods_receipt_lines_are_aggregated_before_validation(self):
        rows = [
            (self.po_item.id, "3", "3", "0", ""),
            (self.po_item.id, "3", "3", "0", ""),
        ]
        request = self._request(
            "post", "/purchasing/goods-receipts/store", self._grn_data(rows=rows)
        )
        self.assertEqual(self._call(goods_receipt_create, request).status_code, 302)
        with tenant_context(self.tenant):
            receipt = GoodsReceipt.objects.get()
            self.assertEqual(GoodsReceiptItem.objects.filter(goods_receipt_id=receipt.id).count(), 1)
            line = GoodsReceiptItem.objects.get(goods_receipt_id=receipt.id)
            self.assertEqual(line.quantity_received, Decimal("6.00"))
            self.assertEqual(line.quantity_accepted, Decimal("6.00"))
            self.po_item.refresh_from_db()
            self.product.refresh_from_db()
            self.assertEqual(self.po_item.received_quantity, Decimal("6.00"))
            self.assertEqual(self.product.current_stock, Decimal("11.00"))

    def test_aggregated_goods_receipt_over_receipt_is_rejected(self):
        rows = [
            (self.po_item.id, "6", "6", "0", ""),
            (self.po_item.id, "5", "5", "0", ""),
        ]
        request = self._request(
            "post", "/purchasing/goods-receipts/store", self._grn_data(rows=rows)
        )
        self.assertEqual(self._call(goods_receipt_create, request).status_code, 200)
        self.assertIn("exceeds remaining", self._message_text(request))
        with tenant_context(self.tenant):
            self.assertEqual(GoodsReceipt.objects.count(), 0)
            self.assertEqual(StockMovement.objects.count(), 0)
            self.po_item.refresh_from_db()
            self.product.refresh_from_db()
            self.assertEqual(self.po_item.received_quantity, ZERO)
            self.assertEqual(self.product.current_stock, Decimal("5.00"))

    def test_stale_goods_receipt_remaining_quantity_is_rejected(self):
        with tenant_context(self.tenant):
            PurchaseOrderItem.objects.filter(pk=self.po_item.pk).update(
                received_quantity=Decimal("8.00")
            )
        rows = [(self.po_item.id, "3", "3", "0", "")]
        request = self._request(
            "post", "/purchasing/goods-receipts/store", self._grn_data(rows=rows)
        )
        self.assertEqual(self._call(goods_receipt_create, request).status_code, 200)
        with tenant_context(self.tenant):
            self.assertEqual(GoodsReceipt.objects.count(), 0)
            self.product.refresh_from_db()
            self.assertEqual(self.product.current_stock, Decimal("5.00"))

    def test_missing_bill_account_mapping_rolls_back_bill_and_journal(self):
        with tenant_context(self.tenant):
            self.accounts["2000"].delete()
        request = self._request("post", "/purchasing/supplier-bills/store", self._bill_data())
        response = self._call(supplier_bill_create, request)
        self.assertEqual(response.status_code, 200)
        message = self._message_text(request)
        self.assertIn("Supplier bill was not recorded", message)
        self.assertIn("2000", message)
        with tenant_context(self.tenant):
            self.assertEqual(SupplierBill.objects.count(), 0)
            self.assertEqual(JournalEntry.objects.count(), 0)

    def test_supplier_bill_approval_retry_keeps_first_approval(self):
        bill = self._create_bill(status="received")
        first = self._request("post", f"/purchasing/supplier-bills/approve/{bill.id}")
        self.assertEqual(self._call(supplier_bill_approve, first, bill.id).status_code, 302)
        with tenant_context(self.tenant):
            bill.refresh_from_db()
            approved_at = bill.approved_at
            self.assertEqual(bill.status, "approved")
        second = self._request("post", f"/purchasing/supplier-bills/approve/{bill.id}")
        self.assertEqual(self._call(supplier_bill_approve, second, bill.id).status_code, 302)
        self.assertIn("Only received bills", self._message_text(second))
        with tenant_context(self.tenant):
            bill.refresh_from_db()
            self.assertEqual(bill.approved_at, approved_at)
            self.assertEqual(bill.approved_by, self.user.id)

    def test_supplier_payment_retry_creates_one_payment_and_one_journal(self):
        bill = self._create_bill()
        key = uuid4().hex
        for _ in range(2):
            request = self._request(
                "post",
                "/purchasing/supplier-payments/store",
                self._payment_data(key, "100.00", bill),
            )
            self.assertEqual(self._call(supplier_payment_create, request).status_code, 302)
        with tenant_context(self.tenant):
            payment = SupplierPayment.objects.get(idempotency_key=key)
            self.assertEqual(SupplierPayment.objects.count(), 1)
            bill.refresh_from_db()
            self.assertEqual(bill.status, "paid")
            self.assertEqual(bill.paid_amount, Decimal("100.00"))
            entry = JournalEntry.objects.get(entry_number=f"PMT-{payment.payment_number}")
            lines = list(JournalEntryLine.objects.filter(journal_entry_id=entry.id))
            self.assertEqual(
                sum(line.amount for line in lines if line.entry_type == "debit"),
                Decimal("100.00"),
            )
            self.assertEqual(
                sum(line.amount for line in lines if line.entry_type == "credit"),
                Decimal("100.00"),
            )
            self.accounts["2000"].refresh_from_db()
            self.accounts["1000"].refresh_from_db()
            self.assertEqual(self.accounts["2000"].current_balance, Decimal("100.00"))
            self.assertEqual(self.accounts["1000"].current_balance, Decimal("-100.00"))

    def test_supplier_payment_rechecks_key_after_waiting_for_bill_lock(self):
        bill = self._create_bill()
        key = uuid4().hex
        original_lock = SupplierBill.objects.select_for_update

        def lock_after_concurrent_payment():
            SupplierPayment.objects.create(
                payment_number=f"SP-RACE-{uuid4().hex[:8]}",
                vendor_id=self.vendor.id,
                supplier_bill_id=bill.id,
                payment_date=date.today(),
                amount=Decimal("100.00"),
                payment_method="cash",
                idempotency_key=key,
                created_by=self.user.id,
                created_at=timezone.now(),
            )
            SupplierBill.objects.filter(pk=bill.id).update(
                paid_amount=Decimal("100.00"),
                status="paid",
                paid_at=timezone.now(),
            )
            return original_lock()

        with patch(
            "apps.purchasing.views.SupplierBill.objects.select_for_update",
            side_effect=lock_after_concurrent_payment,
        ):
            request = self._request(
                "post",
                "/purchasing/supplier-payments/store",
                self._payment_data(key, "100.00", bill),
            )
            response = self._call(supplier_payment_create, request)
        self.assertEqual(response.status_code, 302)
        self.assertIn("already recorded", self._message_text(request))
        with tenant_context(self.tenant):
            self.assertEqual(SupplierPayment.objects.count(), 1)
            bill.refresh_from_db()
            self.assertEqual(bill.status, "paid")
            self.assertEqual(bill.paid_amount, Decimal("100.00"))

    def test_supplier_payment_key_reuse_with_different_amount_is_rejected(self):
        bill = self._create_bill()
        key = uuid4().hex
        first = self._request(
            "post",
            "/purchasing/supplier-payments/store",
            self._payment_data(key, "40.00", bill),
        )
        self.assertEqual(self._call(supplier_payment_create, first).status_code, 302)
        second = self._request(
            "post",
            "/purchasing/supplier-payments/store",
            self._payment_data(key, "30.00", bill),
        )
        self.assertEqual(self._call(supplier_payment_create, second).status_code, 200)
        self.assertIn("different supplier, bill, or amount", self._message_text(second))
        with tenant_context(self.tenant):
            self.assertEqual(SupplierPayment.objects.count(), 1)
            bill.refresh_from_db()
            self.assertEqual(bill.paid_amount, Decimal("40.00"))

    def test_supplier_payment_rechecks_fresh_balance_after_form_validation(self):
        bill = self._create_bill()
        original_clean = SupplierPaymentForm.clean

        def clean_then_simulate_concurrent_payment(form):
            cleaned = original_clean(form)
            selected_bill = cleaned.get("supplier_bill")
            if selected_bill:
                SupplierBill.objects.filter(pk=selected_bill.pk).update(
                    paid_amount=Decimal("60.00"),
                    status="partially_paid",
                )
            return cleaned

        with patch(
            "apps.purchasing.views.SupplierPaymentForm.clean",
            clean_then_simulate_concurrent_payment,
        ):
            request = self._request(
                "post",
                "/purchasing/supplier-payments/store",
                self._payment_data(amount="50.00", bill=bill),
            )
            response = self._call(supplier_payment_create, request)
        self.assertEqual(response.status_code, 200)
        self.assertIn("current bill balance", self._message_text(request))
        self.assertIn("40.00", self._message_text(request))
        with tenant_context(self.tenant):
            self.assertEqual(SupplierPayment.objects.count(), 0)
            self.assertEqual(JournalEntry.objects.count(), 0)
            bill.refresh_from_db()
            self.assertEqual(bill.paid_amount, Decimal("60.00"))
            self.assertEqual(bill.status, "partially_paid")

    def test_payment_accounting_failure_rolls_back_payment_and_bill_update(self):
        bill = self._create_bill()
        with tenant_context(self.tenant):
            self.accounts["1000"].delete()
        request = self._request(
            "post",
            "/purchasing/supplier-payments/store",
            self._payment_data(amount="40.00", bill=bill),
        )
        response = self._call(supplier_payment_create, request)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Supplier payment was not recorded", self._message_text(request))
        self.assertIn("1000", self._message_text(request))
        with tenant_context(self.tenant):
            self.assertEqual(SupplierPayment.objects.count(), 0)
            self.assertEqual(JournalEntry.objects.count(), 0)
            bill.refresh_from_db()
            self.assertEqual(bill.status, "approved")
            self.assertEqual(bill.paid_amount, ZERO)

    def test_standalone_supplier_payment_remains_supported(self):
        request = self._request(
            "post",
            "/purchasing/supplier-payments/store",
            self._payment_data(amount="25.00", method="bank_transfer"),
        )
        self.assertEqual(self._call(supplier_payment_create, request).status_code, 302)
        with tenant_context(self.tenant):
            payment = SupplierPayment.objects.get()
            self.assertIsNone(payment.supplier_bill_id)
            self.assertTrue(
                JournalEntry.objects.filter(
                    entry_number=f"PMT-{payment.payment_number}", status="posted"
                ).exists()
            )

    def test_product_create_writes_opening_stock_movement_atomically(self):
        request = self._request("post", "/inventory/products/store", self._product_data())
        self.assertEqual(self._call(product_create, request).status_code, 302)
        with tenant_context(self.tenant):
            product = Product.objects.get(product_code="PRD-WF-NEW")
            self.assertEqual(product.current_stock, Decimal("10.00"))
            self.assertEqual(product.stock, 10)
            movement = StockMovement.objects.get(
                product_id=product.id,
                reference_type="product",
                reference_id=product.id,
            )
            self.assertEqual(movement.movement_type, "adjustment_in")
            self.assertEqual(movement.quantity, Decimal("10.00"))
            self.assertEqual(movement.quantity_before, ZERO)
            self.assertEqual(movement.quantity_after, Decimal("10.00"))

    def test_product_edit_preserves_concurrent_stock_and_updates_other_fields(self):
        original_is_valid = ProductForm.is_valid

        def valid_then_simulate_pos_stock_change(form):
            valid = original_is_valid(form)
            if valid:
                Product.objects.filter(pk=form.instance.pk).update(
                    current_stock=Decimal("7.00"),
                    stock=7,
                )
            return valid

        data = self._product_data(
            product_code=self.product.product_code,
            name="Updated Workflow Widget",
            description="Updated after POS activity",
            unit_price="120.00",
            current_stock="999.00",
        )
        with patch(
            "apps.inventory.views.ProductForm.is_valid",
            valid_then_simulate_pos_stock_change,
        ):
            request = self._request(
                "post", f"/inventory/products/update/{self.product.id}", data
            )
            response = self._call(product_edit, request, self.product.id)
        self.assertEqual(response.status_code, 302)
        with tenant_context(self.tenant):
            self.product.refresh_from_db()
            self.assertEqual(self.product.name, "Updated Workflow Widget")
            self.assertEqual(self.product.description, "Updated after POS activity")
            self.assertEqual(self.product.unit_price, Decimal("120.00"))
            self.assertEqual(self.product.current_stock, Decimal("7.00"))
            self.assertEqual(self.product.stock, 7)
            self.assertEqual(StockMovement.objects.count(), 0)

    def test_product_edit_form_disables_stock_and_links_to_adjustments(self):
        request = self._request("get", f"/inventory/products/edit/{self.product.id}")
        response = self._call(product_edit, request, self.product.id)
        self.assertEqual(response.status_code, 200)
        with tenant_context(self.tenant):
            form = ProductForm(instance=self.product)
            self.assertTrue(form.fields["current_stock"].disabled)
            self.assertEqual(
                form.fields["current_stock"].help_text,
                "Use Stock Adjustments to change stock.",
            )
        self.assertContains(response, "Use Stock Adjustments to change stock.")
        self.assertContains(response, "disabled")

    def test_adjustment_creation_is_draft_only(self):
        data = {
            "adjustment_date": date.today().isoformat(),
            "type": "decrease",
            "reason": "damage",
            "notes": "Draft workflow adjustment",
            **self._formset_data(
                "items",
                [
                    {
                        "product": self.product.id,
                        "quantity": "3",
                        "notes": "Damaged units",
                    }
                ],
            ),
        }
        request = self._request("post", "/inventory/stock-adjustments/store", data)
        self.assertEqual(self._call(stock_adjustment_create, request).status_code, 302)
        with tenant_context(self.tenant):
            adjustment = StockAdjustment.objects.get()
            item = StockAdjustmentItem.objects.get(adjustment_id=adjustment.id)
            self.assertEqual(adjustment.status, "draft")
            self.assertEqual(item.quantity_before, ZERO)
            self.assertEqual(item.quantity_after, ZERO)
            self.product.refresh_from_db()
            self.assertEqual(self.product.current_stock, Decimal("5.00"))
            self.assertEqual(StockMovement.objects.count(), 0)

    def test_adjustment_approval_applies_once_with_actual_quantities(self):
        adjustment = self._create_adjustment(
            "decrease", [(self.product, Decimal("3.00"))]
        )
        for index in range(2):
            request = self._request(
                "post", f"/inventory/stock-adjustments/approve/{adjustment.id}"
            )
            self.assertEqual(
                self._call(stock_adjustment_approve, request, adjustment.id).status_code,
                302,
            )
            if index == 1:
                self.assertIn("Only draft adjustments", self._message_text(request))
        with tenant_context(self.tenant):
            adjustment.refresh_from_db()
            self.product.refresh_from_db()
            item = StockAdjustmentItem.objects.get(adjustment_id=adjustment.id)
            self.assertEqual(adjustment.status, "approved")
            self.assertEqual(self.product.current_stock, Decimal("2.00"))
            self.assertEqual(item.quantity_before, Decimal("5.00"))
            self.assertEqual(item.quantity_after, Decimal("2.00"))
            movements = StockMovement.objects.filter(reference_id=adjustment.id)
            self.assertEqual(movements.count(), 1)
            movement = movements.get()
            self.assertEqual(movement.movement_type, "adjustment_out")
            self.assertEqual(movement.quantity_before, Decimal("5.00"))
            self.assertEqual(movement.quantity_after, Decimal("2.00"))

    def test_insufficient_adjustment_decrease_has_no_partial_effects(self):
        other_product = self._create_product()
        adjustment = self._create_adjustment(
            "decrease",
            [
                (self.product, Decimal("2.00")),
                (other_product, Decimal("2.00")),
            ],
        )
        request = self._request(
            "post", f"/inventory/stock-adjustments/approve/{adjustment.id}"
        )
        self.assertEqual(
            self._call(stock_adjustment_approve, request, adjustment.id).status_code,
            302,
        )
        self.assertIn("Insufficient stock", self._message_text(request))
        with tenant_context(self.tenant):
            adjustment.refresh_from_db()
            self.product.refresh_from_db()
            other_product.refresh_from_db()
            self.assertEqual(adjustment.status, "draft")
            self.assertEqual(self.product.current_stock, Decimal("5.00"))
            self.assertEqual(other_product.current_stock, Decimal("1.00"))
            self.assertEqual(StockMovement.objects.count(), 0)
            for item in StockAdjustmentItem.objects.filter(adjustment_id=adjustment.id):
                self.assertEqual(item.quantity_before, ZERO)
                self.assertEqual(item.quantity_after, ZERO)

    def test_transfer_repeated_completion_writes_one_movement_pair(self):
        transfer = self._create_transfer(Decimal("2.00"))
        for index in range(2):
            request = self._request(
                "post", f"/inventory/stock-transfers/complete/{transfer.id}"
            )
            self.assertEqual(
                self._call(stock_transfer_complete, request, transfer.id).status_code,
                302,
            )
            if index == 1:
                self.assertIn("Only pending transfers", self._message_text(request))
        with tenant_context(self.tenant):
            transfer.refresh_from_db()
            self.product.refresh_from_db()
            item = StockTransferItem.objects.get(transfer_id=transfer.id)
            movements = list(StockMovement.objects.filter(reference_id=transfer.id))
            self.assertEqual(transfer.status, "completed")
            self.assertEqual(item.received_quantity, Decimal("2.00"))
            self.assertEqual(self.product.current_stock, Decimal("5.00"))
            self.assertEqual(len(movements), 2)
            self.assertEqual(
                sorted(movement.movement_type for movement in movements),
                ["transfer_in", "transfer_out"],
            )

    def test_transfer_rechecks_availability_before_writing_movements(self):
        transfer = self._create_transfer(Decimal("6.00"))
        request = self._request(
            "post", f"/inventory/stock-transfers/complete/{transfer.id}"
        )
        self.assertEqual(
            self._call(stock_transfer_complete, request, transfer.id).status_code, 302
        )
        self.assertIn("Insufficient stock", self._message_text(request))
        with tenant_context(self.tenant):
            transfer.refresh_from_db()
            self.product.refresh_from_db()
            self.assertEqual(transfer.status, "pending")
            self.assertEqual(self.product.current_stock, Decimal("5.00"))
            self.assertEqual(StockMovement.objects.filter(reference_id=transfer.id).count(), 0)
