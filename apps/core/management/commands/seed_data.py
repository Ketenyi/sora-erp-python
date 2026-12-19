"""Seed workspace RBAC, with optional explicitly enabled demo data.

Usage:
    python manage.py seed_data --tenant acme
    python manage.py seed_data --tenant acme --demo
"""

import secrets
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.core.models import (
    Attendance,
    BankAccount,
    ChartOfAccount,
    Client,
    Employee,
    Invoice,
    JournalEntry,
    JournalEntryLine,
    Product,
    ProductCategory,
    Quote,
    User,
    UserRole,
    Vendor,
    Warehouse,
)
from apps.core.management.helpers import (
    add_tenant_argument,
    require_demo_workspace,
    resolve_tenant,
)
from apps.core.services import provision_company_settings, provision_tenant_rbac
from apps.core.tenancy import tenant_context
from apps.saas.models import TenantMembership

USERS = [
    {
        "email": "admin@sora.com",
        "username": "admin",
        "first_name": "System",
        "last_name": "Administrator",
        "role": "admin",
        "login_role": "admin",
        "membership_role": "owner",
    },
    {
        "email": "sales@sora.com",
        "username": "sales",
        "first_name": "John",
        "last_name": "Sales",
        "role": "sales",
        "login_role": "sales_rep",
        "membership_role": "member",
    },
    {
        "email": "accounts@sora.com",
        "username": "accounts",
        "first_name": "Jane",
        "last_name": "Accountant",
        "role": "accountant",
        "login_role": "accounts_admin",
        "membership_role": "member",
    },
    {
        "email": "hr@sora.com",
        "username": "hr",
        "first_name": "Mary",
        "last_name": "HR",
        "role": "hr_manager",
        "login_role": "hr_admin",
        "membership_role": "member",
    },
    {
        "email": "manager@sora.com",
        "username": "manager",
        "first_name": "Peter",
        "last_name": "Manager",
        "role": "manager",
        "login_role": "sales_admin",
        "membership_role": "manager",
    },
    {
        "email": "brian.otieno@sora.com",
        "username": "brian",
        "first_name": "Brian",
        "last_name": "Otieno",
        "role": "employee",
        "login_role": "employee",
        "membership_role": "member",
    },
]


class Command(BaseCommand):
    help = "Seed roles and permissions for an explicit workspace; demo data is opt-in."

    def add_arguments(self, parser):
        add_tenant_argument(parser)
        parser.add_argument(
            "--demo",
            action="store_true",
            help="Also create sample users and business data in an isolated workspace.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        self.tenant = resolve_tenant(options["tenant"])
        if options["demo"]:
            require_demo_workspace(self.tenant)

        with tenant_context(self.tenant):
            self.stdout.write("Seeding workspace settings...")
            provision_company_settings(self.tenant)
            self.stdout.write("Seeding workspace roles and permissions...")
            self.roles = provision_tenant_rbac(self.tenant)
            self.demo_admin = None

            if options["demo"]:
                self._seed_demo_users()
                if self.demo_admin is None:
                    raise CommandError("The demo workspace owner account is unavailable.")
                self._seed_demo()

        self.stdout.write(self.style.SUCCESS("Seed complete."))

    def _seed_demo_users(self):
        self.stdout.write("Seeding demo user accounts...")
        for spec in USERS:
            user, created = User.objects.get_or_create(
                email=spec["email"],
                defaults={
                    "username": spec["username"],
                    "first_name": spec["first_name"],
                    "last_name": spec["last_name"],
                    "role": spec["role"],
                    "status": "active",
                    "is_platform_admin": False,
                },
            )
            if created:
                password = secrets.token_urlsafe(18)
                user.set_password(password)
                user.save(update_fields=["password"])
                self.stdout.write(
                    f"  created {spec['email']} (temporary password: {password})"
                )
            else:
                self.stdout.write(f"  exists  {spec['email']} (password unchanged)")
            TenantMembership.objects.get_or_create(
                tenant=self.tenant,
                user=user,
                defaults={"role": spec["membership_role"], "status": "active"},
            )
            UserRole.objects.get_or_create(
                user_id=user.id,
                role_id=self.roles[spec["login_role"]].id,
            )
            if spec["membership_role"] == "owner":
                self.demo_admin = user

    def _seed_demo(self):
        self.stdout.write("Seeding demo business data...")
        now = timezone.now()
        today = timezone.localdate()

        clients = [
            ("CLI-0001", "Acme Holdings Ltd", "Grace Wanjiku", "grace@acme.co.ke", "+254 711 000 001", "Nairobi"),
            ("CLI-0002", "Nova Traders", "David Otieno", "david@novatraders.co.ke", "+254 722 000 002", "Mombasa"),
            ("CLI-0003", "Lakeview Hotels", "Aisha Mohamed", "aisha@lakeview.co.ke", "+254 733 000 003", "Kisumu"),
        ]
        for code, company, contact, email, phone, city in clients:
            Client.objects.get_or_create(
                client_code=code,
                defaults={
                    "company_name": company,
                    "contact_person": contact,
                    "email": email,
                    "phone": phone,
                    "city": city,
                    "country": "Kenya",
                    "status": "active",
                },
            )

        bank, _ = BankAccount.objects.get_or_create(
            account_number="0123456789",
            defaults={
                "bank_name": "Equity Bank",
                "branch": "Westlands",
                "account_name": "Velldot ERP Ltd",
                "swift_code": "EQBLKENA",
                "is_default": 1,
                "status": "active",
            },
        )

        admin = self.demo_admin

        categories = {}
        for code, name, description in [
            ("CAT-0001", "Software Services", "Implementation, support and consultancy"),
            ("CAT-0002", "Hardware", "Scanners, printers and devices"),
        ]:
            category, _ = ProductCategory.objects.get_or_create(
                category_code=code,
                defaults={
                    "category_name": name,
                    "description": description,
                    "status": "active",
                    "created_by": admin.id,
                    "created_at": now,
                },
            )
            categories[name] = category

        for code, name, address, manager in [
            ("WH-0001", "Main Warehouse", "Industrial Area, Nairobi", "Peter Njoroge"),
            ("WH-0002", "Nairobi Branch", "Westlands, Nairobi", "Mary Achieng"),
        ]:
            Warehouse.objects.get_or_create(
                warehouse_code=code,
                defaults={
                    "warehouse_name": name,
                    "address": address,
                    "manager": manager,
                    "is_default": 1 if code == "WH-0001" else 0,
                    "status": "active",
                    "created_at": now,
                },
            )

        for code, company, contact, email, phone, city in [
            ("VEN-0001", "Barcode World Ltd", "James Kariuki", "sales@barcodeworld.co.ke", "+254 720 111 222", "Nairobi"),
            ("VEN-0002", "Office Supplies Kenya", "Lucy Mwende", "orders@officesupplies.co.ke", "+254 721 333 444", "Nairobi"),
        ]:
            Vendor.objects.get_or_create(
                vendor_code=code,
                defaults={
                    "company_name": company,
                    "contact_person": contact,
                    "email": email,
                    "phone": phone,
                    "city": city,
                    "country": "Kenya",
                    "status": "active",
                    "created_by": admin.id,
                    "created_at": now,
                },
            )

        products = [
            ("PRD-0001", "ERP Implementation", "Implementation and configuration", "service", "75000.00", "0.00", "0"),
            ("PRD-0002", "Annual Support Plan", "12-month priority support", "service", "48000.00", "0.00", "0"),
            ("PRD-0003", "Barcode Scanner", "Wireless 2D barcode scanner", "product", "12500.00", "8500.00", "24"),
        ]
        for code, name, description, ptype, price, cost, stock in products:
            category = categories["Hardware" if ptype == "product" else "Software Services"]
            Product.objects.get_or_create(
                product_code=code,
                defaults={
                    "name": name,
                    "product_name": name,
                    "description": description,
                    "category_id": category.id,
                    "type": ptype,
                    "unit": "pcs",
                    "unit_price": Decimal(price),
                    "cost_price": Decimal(cost),
                    "current_stock": Decimal(stock),
                    "stock": int(stock),
                    "reorder_level": Decimal("5") if ptype == "product" else Decimal("0"),
                    "status": "active",
                },
            )
            Product.objects.filter(product_code=code, category_id__isnull=True).update(
                category_id=category.id
            )

        self._seed_accounts(now, admin)
        client = Client.objects.filter(client_code="CLI-0001").first()
        if client:
            quote, created = Quote.objects.get_or_create(
                quote_number="QUO-DEMO-0001",
                defaults={
                    "client_id": client.id,
                    "issue_date": today - timedelta(days=5),
                    "valid_until": today + timedelta(days=25),
                    "status": "sent",
                    "subtotal": Decimal("150000.00"),
                    "tax_amount": Decimal("24000.00"),
                    "total_amount": Decimal("174000.00"),
                    "created_by": admin.id,
                    "bank_account_id": bank.id,
                },
            )
            if created:
                Invoice.objects.get_or_create(
                    invoice_number="INV-DEMO-0001",
                    defaults={
                        "client_id": client.id,
                        "quote_id": quote.id,
                        "invoice_date": today - timedelta(days=2),
                        "due_date": today + timedelta(days=28),
                        "status": "sent",
                        "subtotal": Decimal("150000.00"),
                        "tax_amount": Decimal("24000.00"),
                        "total_amount": Decimal("174000.00"),
                        "paid_amount": Decimal("0.00"),
                        "created_by": admin.id,
                        "bank_account_id": bank.id,
                    },
                )

        for spec in USERS:
            user = User.objects.filter(email=spec["email"]).first()
            if not user or Employee.objects.filter(email=spec["email"]).exists():
                continue
            employee = Employee.objects.create(
                employee_code=f"EMP-{user.id:04d}",
                first_name=spec["first_name"],
                last_name=spec["last_name"],
                email=spec["email"],
                hire_date=today - timedelta(days=400),
                employment_status="active",
                employee_type="full_time",
                job_title=spec["login_role"].replace("_", " ").title(),
                country="Kenya",
                status="active",
                created_by=admin.id,
                created_at=now,
                updated_at=now,
            )
            user.employee_id = employee.id
            user.save(update_fields=["employee_id"])
            for offset in range(3):
                Attendance.objects.get_or_create(
                    employee_id=employee.id,
                    date=today - timedelta(days=offset + 1),
                    defaults={
                        "clock_in": "08:55:00",
                        "clock_out": "17:30:00",
                        "total_hours": Decimal("8.25"),
                        "status": "present",
                        "created_at": now,
                    },
                )

    def _seed_accounts(self, now, admin):
        today = timezone.localdate()
        accounts = [
            ("1000", "Cash and Bank", "asset", "debit"),
            ("1100", "Accounts Receivable", "asset", "debit"),
            ("1200", "Inventory", "asset", "debit"),
            ("1500", "Fixed Assets", "asset", "debit"),
            ("2000", "Accounts Payable", "liability", "credit"),
            ("2100", "VAT Payable", "liability", "credit"),
            ("3000", "Owner's Equity", "equity", "credit"),
            ("3100", "Retained Earnings", "equity", "credit"),
            ("4000", "Sales Revenue", "revenue", "credit"),
            ("4100", "Service Revenue", "revenue", "credit"),
            ("5000", "Cost of Sales", "expense", "debit"),
            ("6000", "Operating Expenses", "expense", "debit"),
            ("6100", "Payroll Expenses", "expense", "debit"),
            ("6200", "Rent Expense", "expense", "debit"),
        ]
        by_code = {}
        for code, name, account_type, normal in accounts:
            account, _ = ChartOfAccount.objects.get_or_create(
                account_code=code,
                defaults={
                    "account_name": name,
                    "account_type": account_type,
                    "normal_balance": normal,
                    "status": "active",
                    "created_by": admin.id,
                    "created_at": now,
                },
            )
            by_code[code] = account

        entries = [
            (
                "JE-DEMO-00001",
                today - timedelta(days=45),
                "Opening balances",
                [
                    ("1000", "debit", "500000.00", "Opening cash position"),
                    ("1100", "debit", "250000.00", "Opening receivables"),
                    ("1500", "debit", "350000.00", "Opening fixed assets"),
                    ("3000", "credit", "900000.00", "Owner capital"),
                    ("3100", "credit", "200000.00", "Retained earnings"),
                ],
            ),
            (
                "JE-DEMO-00002",
                today - timedelta(days=10),
                "Demo invoice INV-DEMO-0001",
                [
                    ("1100", "debit", "174000.00", "Invoice to Acme Holdings"),
                    ("4000", "credit", "150000.00", "Implementation services"),
                    ("2100", "credit", "24000.00", "VAT on sales"),
                ],
            ),
            (
                "JE-DEMO-00003",
                today - timedelta(days=5),
                "Part payment from Acme Holdings",
                [
                    ("1000", "debit", "100000.00", "Payment received"),
                    ("1100", "credit", "100000.00", "Receivable settled"),
                ],
            ),
            (
                "JE-DEMO-00004",
                today - timedelta(days=3),
                "Monthly operating expenses",
                [
                    ("6000", "debit", "62000.00", "Office running costs"),
                    ("1000", "credit", "62000.00", "Paid from bank"),
                ],
            ),
        ]
        for number, entry_date, description, lines in entries:
            entry, created = JournalEntry.objects.get_or_create(
                entry_number=number,
                defaults={
                    "entry_date": entry_date,
                    "description": description,
                    "status": "posted",
                    "created_by": admin.id,
                    "created_at": now,
                    "posted_at": now,
                    "posted_by": admin.id,
                },
            )
            if not created:
                continue
            JournalEntryLine.objects.bulk_create(
                [
                    JournalEntryLine(
                        journal_entry_id=entry.id,
                        account_id=by_code[code].id,
                        entry_type=entry_type,
                        amount=Decimal(amount),
                        description=line_description,
                        created_at=now,
                    )
                    for code, entry_type, amount, line_description in lines
                ]
            )
            for code, entry_type, amount, _line_description in lines:
                account = by_code[code]
                delta = Decimal(amount)
                if entry_type == "credit":
                    delta = -delta
                account.current_balance = (account.current_balance or Decimal("0.00")) + delta
                account.save(update_fields=["current_balance"])
        self.stdout.write(f"  chart of accounts: {len(by_code)} accounts")
