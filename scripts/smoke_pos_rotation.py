"""Smoke test: cashier rotation, PIN gate, barcode lookup, journals and shift report."""

import json
import os
from datetime import timedelta
from decimal import Decimal

import django

from scripts.smoke_guard import require_smoke_context, runtime_password

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
tenant, email, password = require_smoke_context()

from django.db import transaction
from django.test import Client as TestClient
from django.utils import timezone

from apps.core.models import (
    AuditLog,
    ChartOfAccount,
    JournalEntry,
    JournalEntryLine,
    Product,
    User,
)
from apps.core.tenancy import (
    reset_current_tenant,
    set_current_tenant,
    tenant_context,
)
from apps.pos.accounting import account_mapping, validate_mapping
from apps.pos.models import (
    PosCashierPin,
    PosPaymentMethod,
    PosRefund,
    PosSale,
    PosSession,
    PosSessionOperator,
    PosShiftReport,
)
from apps.pos.services import (
    PosError,
    active_operator,
    operator_breakdown,
    pos_policy,
    session_summary,
    set_cashier_pin,
    verify_cashier_pin,
)

ZERO = Decimal("0.00")


class Rollback(Exception):
    pass


client = TestClient(headers={"host": "localhost"})
assert client.login(email=email, password=password)
failures = []
tenant_token = set_current_tenant(tenant)


def check(label, condition, detail=""):
    if condition:
        print(f"PASS {label}")
    else:
        failures.append(label)
        print(f"FAIL {label} {detail}")


def post_json(path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def entry_totals(entry):
    lines = list(JournalEntryLine.objects.filter(journal_entry_id=entry.id))
    debit = sum((line.amount for line in lines if line.entry_type == "debit"), ZERO)
    credit = sum((line.amount for line in lines if line.entry_type == "credit"), ZERO)
    return debit, credit, len(lines)


try:
    with transaction.atomic():
        with tenant_context(tenant):
            PosSessionOperator.objects.filter(left_at__isnull=True).update(
                left_at=timezone.now(), end_reason="smoke_reset"
            )
            PosSession.objects.filter(status="open").update(
                status="closed", closed_at=timezone.now(), closed_by=1
            )
            admin = User.objects.get(email=email)
            stamp = timezone.now().strftime("%H%M%S%f")
            cashier_a_password = runtime_password()
            cashier_b_password = runtime_password()
            no_pos_password = runtime_password()
            cashier_a = User.objects.create_user(
                email=f"rotation-a-{stamp}@sora.com",
                password=cashier_a_password,
                first_name="Amara",
                last_name="Rotation",
                role="sales",
            )
            cashier_b = User.objects.create_user(
                email=f"rotation-b-{stamp}@sora.com",
                password=cashier_b_password,
                first_name="Baraka",
                last_name="Rotation",
                role="sales",
            )
            no_pos = User.objects.create_user(
                email=f"rotation-x-{stamp}@sora.com",
                password=no_pos_password,
                first_name="No",
                last_name="Permission",
                role="employee",
            )
            water = Product.objects.get(product_code="POS-1001")
            water.barcode = f"TST-ROT-{stamp[-8:]}"
            water.save(update_fields=["barcode"])
            barcode = water.barcode
            water_id = water.id
            stock_start = water.current_stock
            mapping = account_mapping()
            clearing_account = ChartOfAccount.objects.filter(
                status="active", account_type="asset"
            ).order_by("account_code").first()
            if clearing_account is not None:
                PosPaymentMethod.objects.filter(
                    enabled=True, is_cash=False, is_credit=False, account_code=""
                ).update(account_code=clearing_account.account_code)
            mapping_errors = validate_mapping(mapping)
        check(
            "strict POS accounting mappings valid",
            not mapping_errors,
            "; ".join(mapping_errors),
        )
        if mapping_errors:
            raise RuntimeError("Configure active POS accounting mappings before smoke testing.")

        pin_row = set_cashier_pin(user_id=cashier_a.id, pin="2468", actor_id=admin.id)
        check("PIN stored hashed", "2468" not in pin_row.pin_hash and len(pin_row.pin_hash) > 30)
        try:
            verify_cashier_pin(cashier_a.id, "2468")
            check("correct PIN verifies", True)
        except PosError as error:
            check("correct PIN verifies", False, error)

        failed_raised = False
        try:
            verify_cashier_pin(cashier_a.id, "0000")
        except PosError:
            failed_raised = True
        with tenant_context(tenant):
            pin_row.refresh_from_db()
        check("wrong PIN rejected", failed_raised)
        check("failed attempt counted", pin_row.failed_attempts == 1, pin_row.failed_attempts)

        for _ in range(4):
            try:
                verify_cashier_pin(cashier_a.id, "0000")
            except PosError:
                pass
        with tenant_context(tenant):
            pin_row.refresh_from_db()
            locked_by_failures = pin_row.is_locked
            failed_audits = AuditLog.objects.filter(action="pos.pin.failed").count()
        check("PIN locks after five failures", locked_by_failures)
        check("PIN failures audited", failed_audits >= 5, failed_audits)

        locked_message = ""
        try:
            verify_cashier_pin(cashier_a.id, "2468")
        except PosError as error:
            locked_message = str(error)
        check("locked PIN rejects even the right code", "Try again" in locked_message, locked_message)

        set_cashier_pin(user_id=cashier_a.id, pin="2468", actor_id=admin.id)
        try:
            verify_cashier_pin(cashier_a.id, "2468")
            check("setting a PIN clears the lock", True)
        except PosError as error:
            check("setting a PIN clears the lock", False, error)

        set_cashier_pin(user_id=cashier_b.id, pin="1357", actor_id=admin.id)
        set_cashier_pin(user_id=no_pos.id, pin="9999", actor_id=admin.id)
        with tenant_context(tenant):
            audit_payloads = list(
                AuditLog.objects.filter(action="pos.pin.set").values_list("new_data", flat=True)
            )
        check("PIN value never audited", not any("2468" in (payload or "") for payload in audit_payloads))

        response = client.post(
            "/pos/sessions/open",
            data={
                "terminal_name": f"Rotation Till {stamp[-4:]}",
                "opening_float": "1000.00",
                "notes": "Rotation smoke",
                "next": "/pos/",
            },
        )
        check("POST session open", response.status_code == 302, response.status_code)
        with tenant_context(tenant):
            session = PosSession.objects.filter(status="open", opened_by=admin.id).first()
            session_id = session.id if session else None
            opener = active_operator(session) if session else None
        check("opener becomes active operator", opener is not None and opener.user_id == admin.id)

        response = client.get("/pos/")
        body = response.content.decode()
        check("GET terminal with operator strip", response.status_code == 200 and "operator-strip" in body)
        check("terminal loads scanner bridge", "pos-scanner.js" in body)
        check("terminal renders lock overlay", "operatorOverlay" in body)

        response = post_json(
            "/pos/api/operator", {"action": "status", "session_id": session_id}
        )
        data = response.json()
        check(
            "operator status returns opener",
            response.status_code == 200
            and data.get("ok")
            and data.get("operator", {}).get("user_id") == admin.id,
            data,
        )

        response = post_json(
            "/pos/api/operator",
            {"action": "switch", "session_id": session_id, "user_id": cashier_a.id, "pin": ""},
        )
        check("switch without PIN blocked", response.status_code == 400, response.json())
        response = post_json(
            "/pos/api/operator",
            {"action": "switch", "session_id": session_id, "user_id": cashier_a.id, "pin": "0000"},
        )
        check("switch with wrong PIN blocked", response.status_code == 400, response.json())
        response = post_json(
            "/pos/api/operator",
            {"action": "switch", "session_id": session_id, "user_id": no_pos.id, "pin": "9999"},
        )
        check(
            "switch without POS permission blocked",
            response.status_code == 400 and "permission" in response.json().get("error", "").lower(),
            response.json(),
        )

        response = post_json(
            "/pos/api/operator",
            {"action": "switch", "session_id": session_id, "user_id": cashier_a.id, "pin": "2468"},
        )
        data = response.json()
        check(
            "switch to cashier succeeds",
            response.status_code == 200
            and data.get("ok")
            and data.get("operator", {}).get("user_id") == cashier_a.id,
            data,
        )
        with tenant_context(tenant):
            active = active_operator(PosSession.objects.get(pk=session_id))
            previous = PosSessionOperator.objects.filter(
                session_id=session_id, user_id=admin.id
            ).order_by("-id").first()
            switch_audits = AuditLog.objects.filter(action="pos.operator.switch").count()
        check("switched window is active", active is not None and active.user_id == cashier_a.id)
        check(
            "outgoing window closed as switch",
            previous is not None and previous.left_at is not None and previous.end_reason == "switch",
        )
        check("operator switches audited", switch_audits >= 1, switch_audits)

        response = client.get(f"/pos/api/lookup?code={barcode}")
        data = response.json()
        check(
            "barcode lookup finds product",
            response.status_code == 200 and data.get("product", {}).get("id") == water_id,
            data,
        )
        response = client.get("/pos/api/lookup?code=POS-1001")
        check("SKU lookup finds product", response.status_code == 200, response.status_code)
        response = client.get("/pos/api/lookup?code=does-not-exist")
        check(
            "unknown barcode returns 404",
            response.status_code == 404 and response.json().get("found") is False,
            response.json(),
        )

        overpay_reference = f"ROT-OVERPAY-{stamp}"
        response = post_json(
            "/pos/checkout",
            {
                "session_id": session_id,
                "items": [{"product_id": water_id, "quantity": 1}],
                "payments": [{"method": "m-pesa", "amount": "100.00", "reference": "OVER-1"}],
                "client_reference": overpay_reference,
            },
        )
        data = response.json()
        check(
            "non-cash overpayment rejected",
            response.status_code == 400 and "cash" in data.get("error", "").lower(),
            data,
        )
        with tenant_context(tenant):
            check(
                "overpayment left no sale",
                not PosSale.objects.filter(client_reference=overpay_reference).exists(),
            )
            check(
                "overpayment left stock untouched",
                Product.objects.get(pk=water_id).current_stock == stock_start,
            )

        response = post_json(
            "/pos/checkout",
            {
                "session_id": session_id,
                "items": [{"product_id": water_id, "quantity": 1}],
                "payments": [{"method": "cash", "amount": "69.60"}],
                "client_reference": f"ROT-A-{stamp}",
                "operator_user_id": cashier_a.id,
            },
        )
        data = response.json()
        check("cashier A checkout", response.status_code == 200 and data.get("ok"), data)
        sale_a_id = data.get("sale_id")
        with tenant_context(tenant):
            sale_a = PosSale.objects.get(pk=sale_a_id)
            check("sale attributed to cashier A", sale_a.operator_id is not None and sale_a.operator.user_id == cashier_a.id)
            check("sale cashier mirrors operator", sale_a.cashier == cashier_a.id)
            sale_entry = JournalEntry.objects.filter(
                entry_number=f"POS-{sale_a.sale_number}"
            ).first()
            debit, credit, line_count = entry_totals(sale_entry) if sale_entry else (ZERO, ZERO, 0)
            check(
                "sale journal posted and balanced",
                sale_entry is not None
                and sale_entry.status == "posted"
                and debit == credit == sale_a.total_amount
                and line_count >= 3,
                f"{debit}/{credit}/{line_count}",
            )
            check("sale journal attributed to cashier A", sale_entry.created_by == cashier_a.id)
            check(
                "sale journal entry number recorded",
                AuditLog.objects.filter(
                    action="pos.sale",
                    record_id=sale_a_id,
                ).exists(),
            )

        response = post_json(
            "/pos/api/operator",
            {"action": "switch", "session_id": session_id, "user_id": cashier_b.id, "pin": "1357"},
        )
        data = response.json()
        check(
            "rotate to cashier B",
            response.status_code == 200
            and data.get("operator", {}).get("user_id") == cashier_b.id,
            data,
        )

        response = client.get(f"/pos/sales/{sale_a_id}/refund")
        check("GET refund form while B active", response.status_code == 200, response.status_code)
        with tenant_context(tenant):
            sale_a = PosSale.objects.get(pk=sale_a_id)
            water_item_id = sale_a.items.get(product_id=water_id).id
        response = client.post(
            f"/pos/sales/{sale_a_id}/refund",
            data={
                "method": "cash",
                f"qty_{water_item_id}": "1",
                f"restock_{water_item_id}": "on",
                "reason": "Rotated cashier refund",
                "idempotency_key": f"ROT-REFUND-{stamp}",
            },
        )
        check("POST refund by cashier B", response.status_code == 302, response.status_code)
        with tenant_context(tenant):
            refund = PosRefund.objects.filter(sale_id=sale_a_id).first()
            check("refund attributed to cashier B", refund is not None and refund.operator_id is not None and refund.operator.user_id == cashier_b.id)
            refund_entry = (
                JournalEntry.objects.filter(entry_number=f"POSR-{refund.refund_number}").first()
                if refund
                else None
            )
            debit, credit, line_count = (
                entry_totals(refund_entry) if refund_entry else (ZERO, ZERO, 0)
            )
            check(
                "refund journal balanced",
                refund_entry is not None
                and debit == credit == refund.total_amount
                and line_count == 3,
                f"{debit}/{credit}/{line_count}",
            )
            check(
                "refund audit attributed to cashier B",
                AuditLog.objects.filter(
                    action="pos.refund", record_id=refund.id, user_id=cashier_b.id
                ).exists(),
            )
            refund_id = refund.id

        response = client.get(f"/pos/refunds/{refund_id}")
        check(
            "refund receipt shows cashier B",
            response.status_code == 200 and "Baraka" in response.content.decode(),
            response.status_code,
        )

        response = post_json(
            "/pos/checkout",
            {
                "session_id": session_id,
                "items": [{"product_id": water_id, "quantity": 1}],
                "payments": [{"method": "cash", "amount": "69.60"}],
                "client_reference": f"ROT-B-{stamp}",
            },
        )
        data = response.json()
        check("cashier B checkout", response.status_code == 200 and data.get("ok"), data)
        sale_b_id = data.get("sale_id")
        with tenant_context(tenant):
            check(
                "sale defaults to the active cashier B",
                bool(sale_b_id)
                and PosSale.objects.get(pk=sale_b_id).operator.user_id == cashier_b.id,
                data,
            )
        if sale_b_id:
            response = client.post(
                f"/pos/sales/{sale_b_id}/void",
                data={"reason": "Rotation smoke void"},
                follow=True,
            )
            check("POST void by cashier B", response.status_code == 200)
            with tenant_context(tenant):
                sale_b = PosSale.objects.get(pk=sale_b_id)
                void_entry = JournalEntry.objects.filter(
                    entry_number=f"POSV-{sale_b.sale_number}"
                ).first()
                debit, credit, line_count = (
                    entry_totals(void_entry) if void_entry else (ZERO, ZERO, 0)
                )
                check("sale voided", sale_b.status == "voided")
                check(
                    "void journal reverses the sale",
                    void_entry is not None
                    and debit == credit == sale_b.total_amount
                    and line_count >= 3,
                    f"{debit}/{credit}/{line_count}",
                )
                check(
                    "void audit written",
                    AuditLog.objects.filter(action="pos.void", record_id=sale_b.id).exists(),
                )

        response = post_json(
            "/pos/api/operator", {"action": "lock", "session_id": session_id}
        )
        check("POST lock", response.status_code == 200 and response.json().get("locked"), response.json())
        with tenant_context(tenant):
            check("lock releases the window", active_operator(PosSession.objects.get(pk=session_id)) is None)
        response = post_json(
            "/pos/checkout",
            {
                "session_id": session_id,
                "items": [{"product_id": water_id, "quantity": 1}],
                "payments": [{"method": "cash", "amount": "69.60"}],
                "client_reference": f"ROT-LOCKED-{stamp}",
            },
        )
        data = response.json()
        check(
            "locked terminal rejects checkout",
            response.status_code == 400 and "locked" in data.get("error", "").lower(),
            data,
        )

        response = post_json(
            "/pos/api/operator",
            {"action": "switch", "session_id": session_id, "user_id": cashier_a.id, "pin": "2468"},
        )
        check("unlock with cashier A PIN", response.status_code == 200, response.json())
        idle_minutes = pos_policy()["operator_idle_minutes"]
        with tenant_context(tenant):
            stale = active_operator(PosSession.objects.get(pk=session_id))
            stale.last_seen_at = timezone.now() - timedelta(minutes=idle_minutes + 1)
            stale.save(update_fields=["last_seen_at"])
        response = post_json(
            "/pos/api/operator", {"action": "status", "session_id": session_id}
        )
        data = response.json()
        check("idle window expires", data.get("locked") is True, data)
        with tenant_context(tenant):
            check(
                "idle expiry audited",
                AuditLog.objects.filter(action="pos.operator.idle", user_id=cashier_a.id).exists(),
            )
        response = client.get("/pos/")
        check(
            "terminal renders locked state",
            response.status_code == 200 and "Terminal locked" in response.content.decode(),
        )

        response = post_json(
            "/pos/api/operator",
            {"action": "switch", "session_id": session_id, "user_id": cashier_b.id, "pin": "1357"},
        )
        check("rotate back to cashier B", response.status_code == 200, response.json())

        response = client.get(f"/pos/sessions/{session_id}/report")
        check(
            "provisional report available",
            response.status_code == 200 and "provisional" in response.content.decode(),
            response.status_code,
        )

        with tenant_context(tenant):
            session = PosSession.objects.get(pk=session_id)
            summary = session_summary(session)
            expected = summary["expected_cash"]
        response = client.post(
            f"/pos/sessions/{session_id}/close",
            data={"closing_float": str(expected), "notes": "Rotation smoke close"},
        )
        check("POST session close", response.status_code == 302, response.status_code)
        check(
            "close redirects to shift report",
            response["Location"].endswith(f"/pos/sessions/{session_id}/report"),
            response["Location"],
        )
        with tenant_context(tenant):
            closed = PosSession.objects.get(pk=session_id)
            report = PosShiftReport.objects.filter(session_id=session_id).first()
            windows_open = PosSessionOperator.objects.filter(
                session_id=session_id, left_at__isnull=True
            ).count()
            breakdown = operator_breakdown(closed)
            close_audits = AuditLog.objects.filter(
                action="pos.session.close", record_id=session_id
            ).count()
        check("session closed balanced", closed.status == "closed" and closed.cash_variance == ZERO)
        check(
            "shift report snapshot stored",
            report is not None
            and report.expected_cash == expected
            and report.counted_cash == expected
            and report.variance == ZERO,
        )
        check("shift close ends windows", windows_open == 0)
        check("shift close audited", close_audits == 1, close_audits)
        names = {row["name"] for row in breakdown}
        by_user = {row["user_id"]: row for row in breakdown}
        check(
            "operator breakdown covers both cashiers",
            cashier_a.id in by_user and cashier_b.id in by_user,
            names,
        )
        check(
            "cashier A sales counted once",
            by_user.get(cashier_a.id, {}).get("sales_count") == 1,
            by_user.get(cashier_a.id),
        )
        check(
            "cashier B refund counted",
            by_user.get(cashier_b.id, {}).get("refunds_count") == 1,
            by_user.get(cashier_b.id),
        )
        check(
            "voided sale excluded from takings",
            by_user.get(cashier_b.id, {}).get("sales_count") == 0,
            by_user.get(cashier_b.id),
        )

        response = client.get(f"/pos/sessions/{session_id}/report")
        body = response.content.decode()
        check(
            "shift report page renders",
            response.status_code == 200
            and "Shift Balancing Report" in body
            and "Operator breakdown" in body
            and "Amara" in body
            and "Baraka" in body,
            response.status_code,
        )
        response = client.get(f"/pos/sessions/{session_id}/report.csv")
        csv_body = response.content.decode("utf-8-sig")
        check(
            "shift report CSV downloads",
            response.status_code == 200
            and response["Content-Type"].startswith("text/csv")
            and "attachment" in response["Content-Disposition"]
            and "Baraka Rotation" in csv_body
            and "Cashier" in csv_body,
            response.get("Content-Disposition"),
        )

        response = client.get("/pos/operators")
        body = response.content.decode()
        check(
            "cashier PIN page renders",
            response.status_code == 200
            and "POS Cashiers" in body
            and cashier_a.get_full_name() in body
            and cashier_b.get_full_name() in body,
            response.status_code,
        )
        response = client.get(f"/pos/sessions/{session_id}")
        check(
            "session detail lists windows",
            response.status_code == 200 and "Cashier windows" in response.content.decode(),
            response.status_code,
        )
        response = client.get(f"/pos/sales/{sale_a_id}")
        check(
            "sale receipt shows cashier A",
            response.status_code == 200 and "Amara" in response.content.decode(),
            response.status_code,
        )

        with tenant_context(tenant):
            check(
                "PIN rows stored per tenant",
                PosCashierPin.objects.filter(user_id__in=[cashier_a.id, cashier_b.id]).count() == 2,
            )
            check(
                "rotation audit trail complete",
                all(
                    AuditLog.objects.filter(action=action).exists()
                    for action in (
                        "pos.pin.set",
                        "pos.pin.failed",
                        "pos.operator.switch",
                        "pos.operator.lock",
                        "pos.operator.idle",
                        "pos.session.open",
                        "pos.session.close",
                        "pos.sale",
                        "pos.refund",
                        "pos.void",
                    )
                ),
            )
            check(
                "posted journal entries are balanced",
                all(
                    debit == credit
                    for debit, credit, _ in (
                        entry_totals(entry)
                        for entry in JournalEntry.objects.filter(status="posted")
                    )
                ),
            )

        raise Rollback
except Rollback:
    pass
finally:
    reset_current_tenant(tenant_token)

print(f"{len(failures)} failure(s)")
for failure in failures:
    print(f"  - {failure}")
raise SystemExit(1 if failures else 0)
