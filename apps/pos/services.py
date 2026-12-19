"""POS checkout engine: totals, credit invoices, refunds and cash-up."""

from __future__ import annotations

import json
import logging
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core.models import AuditLog, Invoice, InvoiceItem, Product, StockMovement, User
from apps.core.permissions import get_access
from apps.core.services import get_company_settings, next_sequence
from apps.core.tenancy import ALL_TENANTS, current_tenant
from apps.pos.models import (
    DEFAULT_PAYMENT_METHODS,
    PosCashierPin,
    PosPayment,
    PosPaymentMethod,
    PosRefund,
    PosRefundItem,
    PosSale,
    PosSaleItem,
    PosSession,
    PosSessionOperator,
    PosShiftReport,
)

logger = logging.getLogger(__name__)

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
HUNDRED = Decimal("100")

PIN_MIN_LENGTH = 4
PIN_MAX_LENGTH = 8
PIN_MAX_ATTEMPTS = 5
PIN_LOCK_MINUTES = 5


class PosError(Exception):
    """Raised when a sale or session action cannot be completed."""


def money(value) -> Decimal:
    return (value or ZERO).quantize(CENT)


def _decimal(value, field: str) -> Decimal:
    try:
        parsed = Decimal(str(value).replace(",", "").strip() or "0")
    except (InvalidOperation, TypeError, ValueError):
        raise PosError(f"{field} is not a valid amount.")
    return parsed


def _truthy(value) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _int_setting(values: dict, key: str, default: int, low: int, high: int) -> int:
    try:
        parsed = int(str(values.get(key) or default).strip())
    except (TypeError, ValueError):
        parsed = default
    return max(low, min(parsed, high))


def pos_policy() -> dict:
    """Workspace POS rules, stored as editable company settings."""
    values = get_company_settings()
    try:
        max_discount = Decimal(
            str(values.get("pos_max_discount_percent") or "100").strip() or "100"
        )
    except InvalidOperation:
        max_discount = HUNDRED
    max_discount = max(ZERO, min(max_discount, HUNDRED))
    return {
        "receipt_footer": (values.get("pos_receipt_footer") or "").strip(),
        "max_discount_percent": max_discount,
        "refund_window_days": _int_setting(values, "pos_refund_window_days", 0, 0, 3650),
        "invoice_due_days": _int_setting(values, "invoice_due_days", 30, 0, 365),
        "operator_idle_minutes": _int_setting(
            values, "pos_operator_idle_minutes", 15, 0, 240
        ),
    }


# ---------------------------------------------------------------------------
# Cashier PINs and operator rotation
# ---------------------------------------------------------------------------
def _audit(
    action,
    *,
    user_id=None,
    table_name="",
    record_id=None,
    new_data=None,
    old_data=None,
    ip_address="",
    user_agent="",
) -> None:
    try:
        AuditLog.objects.create(
            user_id=user_id or 0,
            action=action[:50],
            table_name=(table_name or "")[:50],
            record_id=record_id,
            old_data=json.dumps(old_data, default=str) if old_data else None,
            new_data=json.dumps(new_data, default=str) if new_data else None,
            ip_address=(ip_address or "")[:45] or None,
            user_agent=(user_agent or "")[:1000] or None,
            created_at=timezone.now(),
        )
    except Exception:
        logger.exception("Could not write POS audit event %s", action)


def _names(user_ids) -> dict[int, str]:
    ids = {pk for pk in user_ids if pk}
    if not ids:
        return {}
    return {
        row.id: row.get_full_name() or row.email
        for row in User.objects.filter(id__in=ids)
    }


def _clean_pin(pin) -> str:
    value = str(pin or "").strip()
    if not value.isdigit() or not (PIN_MIN_LENGTH <= len(value) <= PIN_MAX_LENGTH):
        raise PosError(
            f"POS PINs must be {PIN_MIN_LENGTH} to {PIN_MAX_LENGTH} digits."
        )
    return value


def cashier_has_pin(user_id: int) -> bool:
    return PosCashierPin.objects.filter(user_id=user_id).exists()


def set_cashier_pin(*, user_id: int, pin, actor_id=None) -> PosCashierPin:
    target = User.objects.filter(pk=user_id, status="active").first()
    if target is None:
        raise PosError("That cashier account is not active.")
    cleaned = _clean_pin(pin)
    row, _ = PosCashierPin.objects.update_or_create(
        user_id=user_id,
        defaults={
            "pin_hash": make_password(cleaned),
            "failed_attempts": 0,
            "locked_until": None,
            "updated_by": actor_id,
        },
    )
    _audit(
        "pos.pin.set",
        user_id=actor_id or user_id,
        table_name="pos_cashier_pins",
        record_id=row.id,
        new_data={"user_id": user_id},
    )
    return row


def clear_cashier_pin(*, user_id: int, actor_id=None) -> None:
    row = PosCashierPin.objects.filter(user_id=user_id).first()
    if row is None:
        return
    row.delete()
    _audit(
        "pos.pin.clear",
        user_id=actor_id or user_id,
        table_name="pos_cashier_pins",
        record_id=user_id,
    )


def verify_cashier_pin(user_id: int, pin, *, ip_address="", user_agent="") -> None:
    row = PosCashierPin.objects.filter(user_id=user_id).first()
    if row is None:
        raise PosError(
            "No POS PIN is set for this cashier. Ask an administrator to set one."
        )
    now = timezone.now()
    if row.locked_until and row.locked_until > now:
        minutes = max(1, int((row.locked_until - now).total_seconds() // 60) + 1)
        raise PosError(f"Too many incorrect PINs. Try again in about {minutes} minute(s).")
    if not check_password(str(pin or ""), row.pin_hash):
        row.failed_attempts = (row.failed_attempts or 0) + 1
        fields = ["failed_attempts"]
        if row.failed_attempts >= PIN_MAX_ATTEMPTS:
            row.failed_attempts = 0
            row.locked_until = now + timedelta(minutes=PIN_LOCK_MINUTES)
            fields.append("locked_until")
        row.save(update_fields=fields)
        _audit(
            "pos.pin.failed",
            user_id=user_id,
            table_name="pos_cashier_pins",
            record_id=row.id,
            new_data={"locked": bool(row.locked_until and row.locked_until > now)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        raise PosError("Incorrect POS PIN.")
    row.failed_attempts = 0
    row.locked_until = None
    row.save(update_fields=["failed_attempts", "locked_until"])


def _end_operator_row(row, *, actor_id, reason: str, now=None):
    if row.left_at is not None:
        return row
    now = now or timezone.now()
    row.left_at = now
    row.last_seen_at = now
    row.ended_by = actor_id
    row.end_reason = (reason or "")[:20]
    row.save(update_fields=["left_at", "last_seen_at", "ended_by", "end_reason"])
    return row


def active_operator(session, *, expire=True):
    row = (
        PosSessionOperator.objects.filter(session=session, left_at__isnull=True)
        .order_by("-joined_at", "-id")
        .first()
    )
    if row is None:
        return None
    policy = pos_policy()
    idle_minutes = policy["operator_idle_minutes"]
    if (
        expire
        and idle_minutes
        and row.last_seen_at
        and row.last_seen_at + timedelta(minutes=idle_minutes) <= timezone.now()
    ):
        _end_operator_row(row, actor_id=None, reason="idle")
        _audit(
            "pos.operator.idle",
            user_id=row.user_id,
            table_name="pos_session_operators",
            record_id=row.id,
            new_data={
                "session_id": session.id,
                "idle_minutes": idle_minutes,
            },
        )
        return None
    return row


def touch_operator(session, *, now=None):
    """Refresh the active operator and enforce the idle lock."""
    now = now or timezone.now()
    row = (
        PosSessionOperator.objects.filter(session=session, left_at__isnull=True)
        .order_by("-joined_at", "-id")
        .first()
    )
    if row is None:
        return None
    idle_minutes = pos_policy()["operator_idle_minutes"]
    if idle_minutes and row.last_seen_at + timedelta(minutes=idle_minutes) <= now:
        _end_operator_row(row, actor_id=None, reason="idle", now=now)
        _audit(
            "pos.operator.idle",
            user_id=row.user_id,
            table_name="pos_session_operators",
            record_id=row.id,
            new_data={"session_id": session.id, "idle_minutes": idle_minutes},
        )
        return None
    row.last_seen_at = now
    row.save(update_fields=["last_seen_at"])
    return row


def start_operator(
    session,
    *,
    user_id: int,
    pin,
    actor_id=None,
    reason: str = "switch",
    ip_address="",
    user_agent="",
):
    """Verify a cashier PIN and open a new operator window on the session."""
    if session.status != "open":
        raise PosError("This till session is closed. Open a new session first.")
    target = User.objects.filter(pk=user_id, status="active").first()
    if target is None:
        raise PosError("That cashier account is not active.")
    if not get_access(target).can("pos", "create"):
        raise PosError("That user does not have permission to take POS sales.")
    verify_cashier_pin(user_id, pin, ip_address=ip_address, user_agent=user_agent)
    now = timezone.now()
    with transaction.atomic():
        current = (
            PosSessionOperator.objects.select_for_update()
            .filter(session=session, left_at__isnull=True)
            .first()
        )
        if current is not None and current.user_id == user_id:
            current.last_seen_at = now
            current.save(update_fields=["last_seen_at"])
            return current
        previous_user = current.user_id if current else None
        if current is not None:
            _end_operator_row(
                current, actor_id=actor_id or user_id, reason=reason, now=now
            )
        row = PosSessionOperator.objects.create(
            session=session,
            user_id=user_id,
            joined_at=now,
            last_seen_at=now,
            joined_by=actor_id or user_id,
        )
        _audit(
            "pos.operator.switch",
            user_id=actor_id or user_id,
            table_name="pos_session_operators",
            record_id=row.id,
            new_data={
                "session_id": session.id,
                "operator_user_id": user_id,
                "previous_user_id": previous_user,
            },
            ip_address=ip_address,
            user_agent=user_agent,
        )
    return row


def lock_terminal(
    session,
    *,
    actor_id,
    reason: str = "manual",
    ip_address="",
    user_agent="",
):
    if session.status != "open":
        return None
    with transaction.atomic():
        row = (
            PosSessionOperator.objects.select_for_update()
            .filter(session=session, left_at__isnull=True)
            .first()
        )
        if row is None:
            return None
        _end_operator_row(row, actor_id=actor_id, reason=reason)
        _audit(
            "pos.operator.lock",
            user_id=actor_id,
            table_name="pos_session_operators",
            record_id=row.id,
            new_data={"session_id": session.id, "operator_user_id": row.user_id},
            ip_address=ip_address,
            user_agent=user_agent,
        )
    return row


def resolve_sale_operator(
    session,
    *,
    cashier_id,
    operator_user_id=None,
    pin=None,
    ip_address="",
    user_agent="",
):
    """Resolve the authenticated operator who owns this sale."""
    row = touch_operator(session)
    target = operator_user_id or cashier_id
    if row is not None:
        if operator_user_id is None or row.user_id == operator_user_id:
            return row
        if not pin:
            raise PosError(
                "This terminal is signed in as another cashier. Enter a PIN to switch."
            )
        return start_operator(
            session,
            user_id=target,
            pin=pin,
            actor_id=cashier_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    if pin:
        return start_operator(
            session,
            user_id=target,
            pin=pin,
            actor_id=cashier_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    has_windows = PosSessionOperator.objects.filter(session=session).exists()
    if not has_windows and target == session.opened_by:
        now = timezone.now()
        return PosSessionOperator.objects.create(
            session=session,
            user_id=target,
            joined_at=now,
            last_seen_at=now,
            joined_by=target,
        )
    raise PosError("The terminal is locked. Enter your POS PIN to continue.")


def operator_breakdown(session) -> list[dict]:
    """Per-cashier takings plus the rotation timeline for a session."""
    windows = list(
        PosSessionOperator.objects.filter(session=session).order_by("joined_at", "id")
    )
    sales = list(
        PosSale.objects.filter(session=session, status="completed").values(
            "cashier", "total_amount", "refunded_amount"
        )
    )
    refunds = list(
        PosRefund.objects.filter(session=session).values(
            "refunded_by", "total_amount"
        )
    )
    names = _names(
        {row.user_id for row in windows}
        | {row["cashier"] for row in sales}
        | {row["refunded_by"] for row in refunds}
    )
    grouped: dict[int, dict] = {}

    def bucket(user_id):
        return grouped.setdefault(
            user_id,
            {
                "user_id": user_id,
                "name": names.get(user_id, f"User #{user_id}"),
                "sales_count": 0,
                "sales_total": ZERO,
                "refunds_count": 0,
                "refunds_total": ZERO,
                "windows": [],
                "active": False,
            },
        )

    for row in windows:
        entry = bucket(row.user_id)
        entry["windows"].append(
            {
                "joined_at": row.joined_at,
                "left_at": row.left_at,
                "end_reason": row.end_reason,
            }
        )
        if row.left_at is None:
            entry["active"] = True
    for row in sales:
        entry = bucket(row["cashier"])
        entry["sales_count"] += 1
        entry["sales_total"] += row["total_amount"]
    for row in refunds:
        entry = bucket(row["refunded_by"])
        entry["refunds_count"] += 1
        entry["refunds_total"] += row["total_amount"]
    rows = []
    for entry in grouped.values():
        entry["sales_total"] = money(entry["sales_total"])
        entry["refunds_total"] = money(entry["refunds_total"])
        entry["net"] = money(entry["sales_total"] - entry["refunds_total"])
        rows.append(entry)
    rows.sort(key=lambda row: row["windows"][0]["joined_at"] if row["windows"] else timezone.now())
    return rows


# ---------------------------------------------------------------------------
# Tender types
# ---------------------------------------------------------------------------
def sync_payment_methods() -> None:
    """Seed the default tenders once per workspace; admins own them afterwards."""
    tenant = current_tenant()
    if tenant is None or tenant is ALL_TENANTS:
        return
    if PosPaymentMethod.objects.exists():
        return
    for spec in DEFAULT_PAYMENT_METHODS:
        PosPaymentMethod.objects.get_or_create(code=spec["code"], defaults=spec)


def payment_methods(*, enabled_only=True) -> list[PosPaymentMethod]:
    sync_payment_methods()
    queryset = PosPaymentMethod.objects.all()
    if enabled_only:
        queryset = queryset.filter(enabled=True)
    return list(queryset.order_by("sort_order", "id"))


def method_map(*, enabled_only=False) -> dict[str, PosPaymentMethod]:
    return {row.code: row for row in payment_methods(enabled_only=enabled_only)}


def method_labels() -> dict[str, str]:
    return {row.code: row.label for row in payment_methods(enabled_only=False)}


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------
def _normalise_payments(payments) -> list[dict]:
    available = method_map(enabled_only=True)
    rows = []
    for raw in payments or []:
        method = (raw.get("method") or "").strip()
        tender = available.get(method)
        if tender is None:
            raise PosError("Choose an enabled payment method.")
        amount = money(_decimal(raw.get("amount"), "Payment amount"))
        if amount < ZERO:
            raise PosError("Payment amounts cannot be negative.")
        if amount == ZERO:
            continue
        reference = (raw.get("reference") or "").strip()[:120]
        if tender.requires_reference and not reference:
            raise PosError(f"Add the {tender.label} transaction reference.")
        rows.append(
            {
                "method": method,
                "amount": amount,
                "reference": reference,
                "tender": tender,
            }
        )
    if not rows:
        raise PosError("Add at least one payment.")
    return rows


def _normalise_items(items) -> dict[int, Decimal]:
    quantities: dict[int, Decimal] = {}
    for raw in items or []:
        try:
            product_id = int(raw.get("product_id"))
        except (TypeError, ValueError):
            raise PosError("One of the cart lines is invalid.")
        quantity = _decimal(raw.get("quantity"), "Quantity")
        if quantity <= ZERO:
            raise PosError("Quantities must be greater than zero.")
        quantities[product_id] = quantities.get(product_id, ZERO) + quantity
    if not quantities:
        raise PosError("The cart is empty.")
    return quantities


def _sale_matches_request(
    sale: PosSale,
    *,
    session_id: int,
    client_id: int | None,
    discount: Decimal,
    quantities: dict[int, Decimal],
    payment_rows: list[dict],
) -> bool:
    stored_quantities: dict[int, Decimal] = {}
    for item in sale.items.all():
        stored_quantities[item.product_id] = (
            stored_quantities.get(item.product_id, ZERO) + item.quantity
        )
    stored_payments = sorted(
        (
            payment.method,
            money(payment.amount),
            (payment.reference or "").strip(),
        )
        for payment in sale.payments.all()
    )
    requested_payments = sorted(
        (row["method"], row["amount"], row["reference"]) for row in payment_rows
    )
    return (
        sale.session_id == session_id
        and sale.client_id == client_id
        and money(sale.discount_amount) == discount
        and stored_quantities == quantities
        and stored_payments == requested_payments
    )


def _allocate_discount(lines, discount: Decimal) -> list[Decimal]:
    base = sum((line["line_total"] for line in lines), ZERO)
    if discount <= ZERO or base <= ZERO:
        return [ZERO for _ in lines]
    shares = []
    remaining = discount
    for index, line in enumerate(lines):
        if index == len(lines) - 1:
            share = remaining
        else:
            share = money(discount * line["line_total"] / base)
            remaining -= share
        shares.append(max(share, ZERO))
    return shares


def _queue(fn, document, actor_id: int) -> None:
    try:
        fn(document, actor_id=actor_id)
    except Exception:
        logger.exception("Could not queue %s for eTIMS", getattr(document, "pk", "?"))


# ---------------------------------------------------------------------------
# Checkout
# ---------------------------------------------------------------------------
def create_sale(
    *,
    session: PosSession,
    cashier_id: int,
    items,
    payments,
    discount=ZERO,
    client=None,
    customer_name="",
    customer_phone="",
    notes="",
    sold_at=None,
    client_reference="",
    operator_user_id=None,
    pin=None,
    ip_address="",
    user_agent="",
) -> PosSale:
    reference = (client_reference or "").strip()[:64]
    if not reference:
        raise PosError("A client reference is required for checkout.")
    quantities = _normalise_items(items)
    payment_rows = _normalise_payments(payments)
    discount = money(_decimal(discount, "Discount"))
    if discount < ZERO:
        raise PosError("Discount cannot be negative.")
    sold_at = sold_at or timezone.now()
    policy = pos_policy()
    client_id = client.pk if client is not None else None

    for attempt in range(2):
        try:
            with transaction.atomic():
                locked_session = PosSession.objects.select_for_update().get(pk=session.pk)
                existing = PosSale.objects.filter(client_reference=reference).first()
                if existing is not None:
                    if _sale_matches_request(
                        existing,
                        session_id=locked_session.id,
                        client_id=client_id,
                        discount=discount,
                        quantities=quantities,
                        payment_rows=payment_rows,
                    ):
                        return existing
                    raise PosError(
                        "This client reference was already used for a different checkout."
                    )
                if locked_session.status != "open":
                    raise PosError(
                        "This till session is closed. Open a new session to sell."
                    )
                operator = resolve_sale_operator(
                    locked_session,
                    cashier_id=cashier_id,
                    operator_user_id=operator_user_id,
                    pin=pin,
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
                return _persist_sale(
                    session=locked_session,
                    operator=operator,
                    actor_id=cashier_id,
                    quantities=quantities,
                    payment_rows=payment_rows,
                    discount=discount,
                    client=client,
                    customer_name=customer_name,
                    customer_phone=customer_phone,
                    notes=notes,
                    sold_at=sold_at,
                    reference=reference,
                    policy=policy,
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
        except IntegrityError:
            if reference and attempt == 0:
                existing = PosSale.objects.filter(client_reference=reference).first()
                if existing is not None:
                    if _sale_matches_request(
                        existing,
                        session_id=session.pk,
                        client_id=client_id,
                        discount=discount,
                        quantities=quantities,
                        payment_rows=payment_rows,
                    ):
                        return existing
                    raise PosError(
                        "This client reference was already used for a different checkout."
                    )
            raise
    raise PosError("The sale could not be completed.")


def _persist_sale(
    *,
    session,
    operator,
    actor_id,
    quantities,
    payment_rows,
    discount,
    client,
    customer_name,
    customer_phone,
    notes,
    sold_at,
    reference,
    policy,
    ip_address="",
    user_agent="",
) -> PosSale:
    products = {
        product.id: product
        for product in Product.objects.select_for_update()
        .filter(id__in=quantities.keys())
        .order_by("pk")
    }
    if set(quantities) - set(products):
        raise PosError("One of the products in the cart is no longer available.")

    lines = []
    subtotal = ZERO
    for product_id, quantity in quantities.items():
        product = products[product_id]
        if product.status != "active":
            raise PosError(f"{product.name} is no longer available for sale.")
        if product.type != "service":
            on_hand = product.current_stock or ZERO
            if on_hand < quantity:
                raise PosError(
                    f"Only {on_hand:.2f} {product.unit or 'units'} of {product.name} remain in stock."
                )
        unit_price = money(product.unit_price or ZERO)
        line_total = money(unit_price * quantity)
        subtotal += line_total
        lines.append(
            {
                "product": product,
                "quantity": quantity,
                "unit_price": unit_price,
                "tax_rate": product.tax_rate or ZERO,
                "line_total": line_total,
            }
        )

    subtotal = money(subtotal)
    if discount > subtotal:
        raise PosError("Discount cannot exceed the value of the goods.")
    max_discount = money(subtotal * policy["max_discount_percent"] / HUNDRED)
    if discount > max_discount:
        raise PosError(
            f"Discounts are limited to {policy['max_discount_percent']:.2f}% of this sale."
        )

    shares = _allocate_discount(lines, discount)
    tax_amount = ZERO
    for line, share in zip(lines, shares):
        line["discount_share"] = share
        line["line_tax"] = money((line["line_total"] - share) * line["tax_rate"] / HUNDRED)
        tax_amount += line["line_tax"]
    tax_amount = money(tax_amount)
    total = money(subtotal - discount + tax_amount)

    paid = money(sum((row["amount"] for row in payment_rows), ZERO))
    if paid + CENT < total:
        raise PosError(f"Payments cover {paid:.2f}, but the sale total is {total:.2f}.")

    cash_paid = money(
        sum((row["amount"] for row in payment_rows if row["tender"].is_cash), ZERO)
    )
    credit_paid = money(
        sum((row["amount"] for row in payment_rows if row["tender"].is_credit), ZERO)
    )
    non_cash_paid = money(paid - cash_paid)
    if credit_paid > total:
        raise PosError("The on-account amount cannot exceed the sale total.")
    if non_cash_paid > total + CENT:
        raise PosError(
            "Only cash can be tendered above the amount due. Reduce the non-cash amount."
        )
    change = money(max(cash_paid - (total - non_cash_paid), ZERO))
    if credit_paid > ZERO and client is None:
        raise PosError("Select a customer before putting a sale on account.")

    cashier_id = operator.user_id
    sale = PosSale.objects.create(
        sale_number=next_sequence("POS", "pos_sales", "sale_number"),
        session=session,
        client=client,
        customer_name=(customer_name or "").strip()[:150],
        customer_phone=(customer_phone or "").strip()[:30],
        subtotal=subtotal,
        discount_amount=discount,
        tax_amount=tax_amount,
        total_amount=total,
        amount_paid=paid,
        change_amount=change,
        status="completed",
        cashier=cashier_id,
        operator=operator,
        client_reference=reference,
        notes=(notes or "").strip(),
        created_at=sold_at,
    )

    for line in lines:
        PosSaleItem.objects.create(
            sale=sale,
            product=line["product"],
            description=line["product"].name,
            quantity=line["quantity"],
            unit_price=line["unit_price"],
            tax_rate=line["tax_rate"],
            line_total=line["line_total"],
        )

    for row in payment_rows:
        PosPayment.objects.create(
            sale=sale,
            method=row["method"],
            amount=row["amount"],
            reference=row["reference"],
            created_at=sold_at,
        )

    for line in lines:
        product = line["product"]
        if product.type == "service":
            continue
        before = product.current_stock or ZERO
        after = before - line["quantity"]
        product.current_stock = after
        product.stock = int(after)
        product.updated_by = cashier_id
        product.save(update_fields=["current_stock", "stock", "updated_by", "updated_at"])
        StockMovement.objects.create(
            product_id=product.id,
            movement_type="sale",
            quantity=line["quantity"],
            quantity_before=before,
            quantity_after=after,
            reference_type="pos_sale",
            reference_id=sale.id,
            reference_number=sale.sale_number,
            unit_price=line["unit_price"],
            total_value=money(line["quantity"] * line["unit_price"]),
            notes=f"POS sale {sale.sale_number}",
            created_by=cashier_id,
            created_at=sold_at,
        )

    if credit_paid > ZERO:
        invoice = _create_credit_invoice(
            sale=sale,
            lines=lines,
            client=client,
            credit_paid=credit_paid,
            paid=paid,
            change=change,
            policy=policy,
            cashier_id=cashier_id,
            sold_at=sold_at,
        )
        sale.invoice = invoice
        sale.save(update_fields=["invoice"])

    from apps.core.etims import enqueue_sale
    from apps.pos import accounting

    journal = accounting.post_sale(sale, user_id=cashier_id)
    _queue(enqueue_sale, sale, cashier_id)
    _audit(
        "pos.sale",
        user_id=cashier_id,
        table_name="pos_sales",
        record_id=sale.id,
        new_data={
            "sale_number": sale.sale_number,
            "session_id": session.id,
            "operator_user_id": cashier_id,
            "actor_user_id": actor_id,
            "total": str(total),
            "change": str(change),
            "journal_entry": journal.entry_number,
            "payment_methods": [row["method"] for row in payment_rows],
            "items": len(lines),
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return sale


def _create_credit_invoice(
    *,
    sale,
    lines,
    client,
    credit_paid,
    paid,
    change,
    policy,
    cashier_id,
    sold_at,
) -> Invoice:
    invoice_paid = money(max(min(paid - change - credit_paid, sale.total_amount), ZERO))
    if invoice_paid + CENT >= sale.total_amount:
        status = "paid"
    elif invoice_paid > ZERO:
        status = "partial"
    else:
        status = "sent"
    local_day = timezone.localtime(sold_at).date()
    due_days = policy["invoice_due_days"]
    invoice = Invoice.objects.create(
        invoice_number=next_sequence("INV", "invoices", "invoice_number"),
        client_id=client.id,
        invoice_date=local_day,
        due_date=local_day + timedelta(days=due_days),
        status=status,
        subtotal=sale.subtotal,
        discount_amount=sale.discount_amount,
        tax_amount=sale.tax_amount,
        total_amount=sale.total_amount,
        paid_amount=invoice_paid,
        notes=f"POS sale {sale.sale_number} on {sale.session.terminal_name}.",
        payment_terms=f"Net {due_days}",
        created_by=cashier_id,
    )
    InvoiceItem.objects.bulk_create(
        [
            InvoiceItem(
                invoice_id=invoice.id,
                product_id=line["product"].id,
                description=line["product"].name,
                quantity=line["quantity"],
                unit_price=line["unit_price"],
                discount=ZERO,
                total=line["line_total"],
            )
            for line in lines
        ]
    )
    return invoice


# ---------------------------------------------------------------------------
# Void and refund
# ---------------------------------------------------------------------------
def submitted_etims_for_sale(sale):
    from apps.core.models import EtimsSubmission

    return (
        EtimsSubmission.objects.filter(pos_sale=sale)
        .exclude(status="cancelled")
        .order_by("-id")
        .first()
    )


def void_sale(
    sale: PosSale,
    user_id: int,
    reason: str = "",
    *,
    ip_address="",
    user_agent="",
) -> PosSale:
    now = timezone.now()
    with transaction.atomic():
        locked_session = PosSession.objects.select_for_update().get(pk=sale.session_id)
        locked_sale = PosSale.objects.select_for_update().get(pk=sale.pk)
        if locked_sale.status == "voided":
            raise PosError("This sale has already been voided.")
        if locked_session.status != "open":
            raise PosError(
                "Sales from a closed shift cannot be voided. Reopen is not supported."
            )
        if locked_sale.refunds.exists():
            raise PosError(
                "This sale has refunds. Refund the remaining items instead of voiding."
            )
        if locked_sale.invoice_id:
            raise PosError(
                "This sale was invoiced on account. Cancel or credit the invoice instead."
            )
        filed = submitted_etims_for_sale(locked_sale)
        if filed is not None and filed.status == "submitted":
            raise PosError(
                "This receipt has been accepted by KRA. Process a refund so a credit note is issued."
            )

        items = list(locked_sale.items.select_related("product").order_by("pk"))
        product_ids = sorted(
            {
                item.product_id
                for item in items
                if item.product_id is not None and item.product.type != "service"
            }
        )
        products = {
            product.id: product
            for product in Product.objects.select_for_update()
            .filter(id__in=product_ids)
            .order_by("pk")
        }
        for item in items:
            product = products.get(item.product_id)
            if product is None or product.type == "service":
                continue
            before = product.current_stock or ZERO
            after = before + item.quantity
            product.current_stock = after
            product.stock = int(after)
            product.updated_by = user_id
            product.save(
                update_fields=["current_stock", "stock", "updated_by", "updated_at"]
            )
            StockMovement.objects.create(
                product_id=product.id,
                movement_type="return_in",
                quantity=item.quantity,
                quantity_before=before,
                quantity_after=after,
                reference_type="pos_void",
                reference_id=locked_sale.id,
                reference_number=locked_sale.sale_number,
                unit_price=item.unit_price,
                total_value=money(item.quantity * item.unit_price),
                notes=f"Voided POS sale {locked_sale.sale_number}",
                created_by=user_id,
                created_at=now,
            )
        locked_sale.status = "voided"
        note = (reason or "").strip()
        if note:
            locked_sale.notes = (
                f"{locked_sale.notes}\nVoid: {note}".strip()
                if locked_sale.notes
                else f"Void: {note}"
            )
        locked_sale.save(update_fields=["status", "notes"])
        from apps.core.etims import cancel_pending_for_sale
        from apps.pos import accounting

        cancel_pending_for_sale(
            locked_sale, reason=f"Sale voided: {note or 'no reason given'}"
        )
        accounting.reverse_sale(locked_sale, user_id=user_id)
        _audit(
            "pos.void",
            user_id=user_id,
            table_name="pos_sales",
            record_id=locked_sale.id,
            new_data={
                "sale_number": locked_sale.sale_number,
                "reason": note,
                "total": str(locked_sale.total_amount),
            },
            ip_address=ip_address,
            user_agent=user_agent,
        )
    return locked_sale


def refunded_quantities(sale) -> dict[int, Decimal]:
    rows = PosRefundItem.objects.filter(refund__sale=sale).values("sale_item_id").annotate(
        quantity=Sum("quantity")
    )
    return {row["sale_item_id"]: row["quantity"] for row in rows}


def refundable_items(sale) -> list[dict]:
    refunded = refunded_quantities(sale)
    rows = []
    for item in sale.items.select_related("product"):
        already = refunded.get(item.id, ZERO)
        remaining = max(item.quantity - already, ZERO)
        rows.append(
            {
                "item": item,
                "refunded": already,
                "remaining": remaining,
                "refundable": remaining > ZERO,
                "tracked": bool(item.product and item.product.type != "service"),
            }
        )
    return rows


def create_refund(
    *,
    sale: PosSale,
    session: PosSession,
    items,
    method: str,
    reference: str = "",
    reason: str = "",
    user_id: int,
    refunded_at=None,
    operator=None,
    idempotency_key: str,
    ip_address="",
    user_agent="",
) -> PosRefund:
    key = (idempotency_key or "").strip()
    if not key:
        raise PosError("A refund idempotency key is required.")
    if len(key) > 64:
        raise PosError("The refund idempotency key is too long.")

    requested: dict[int, dict] = {}
    for raw in items or []:
        try:
            sale_item_id = int(raw.get("sale_item_id"))
        except (TypeError, ValueError):
            raise PosError("One of the refund lines is invalid.")
        quantity = _decimal(raw.get("quantity"), "Refund quantity")
        if quantity < ZERO:
            raise PosError("Refund quantities cannot be negative.")
        if quantity == ZERO:
            continue
        restock = _truthy(raw.get("restock", True))
        if sale_item_id in requested:
            if requested[sale_item_id]["restock"] != restock:
                raise PosError(
                    "Duplicate refund lines for one item must use the same restock choice."
                )
            requested[sale_item_id]["quantity"] += quantity
        else:
            requested[sale_item_id] = {
                "sale_item_id": sale_item_id,
                "quantity": quantity,
                "restock": restock,
            }
    if not requested:
        raise PosError("Enter the quantity to refund on at least one line.")

    refunded_at = refunded_at or timezone.now()
    cashier_id = operator.user_id if operator else user_id
    for attempt in range(2):
        try:
            with transaction.atomic():
                locked_session = PosSession.objects.select_for_update().get(pk=session.pk)
                locked_sale = PosSale.objects.select_for_update().get(pk=sale.pk)
                existing = PosRefund.objects.filter(idempotency_key=key).first()
                if existing is not None:
                    if existing.sale_id == locked_sale.id and existing.session_id == locked_session.id:
                        return existing
                    raise PosError(
                        "This refund key was already used for a different sale or session."
                    )
                if locked_sale.status != "completed":
                    raise PosError("Only completed sales can be refunded.")
                if locked_session.status != "open":
                    raise PosError("Open a till session before processing a refund.")
                if locked_sale.invoice_id:
                    raise PosError(
                        "This sale was invoiced on account. Issue a credit note from the invoice instead."
                    )
                policy = pos_policy()
                if policy["refund_window_days"]:
                    cutoff = timezone.now() - timedelta(days=policy["refund_window_days"])
                    if locked_sale.created_at < cutoff:
                        raise PosError(
                            f"Refunds are only allowed within {policy['refund_window_days']} days of the sale."
                        )
                tender = method_map(enabled_only=True).get((method or "").strip())
                if tender is None:
                    raise PosError("Choose an enabled refund method.")
                if tender.is_credit:
                    raise PosError(
                        "Refunds cannot be paid back to a customer account from the till."
                    )
                reference = (reference or "").strip()[:120]
                if tender.requires_reference and not reference:
                    raise PosError(f"Add the {tender.label} refund reference.")
                reason = (reason or "").strip()[:250]
                if not reason:
                    raise PosError("Record a reason for the refund.")

                sale_items = {
                    item.id: item
                    for item in locked_sale.items.select_related("product").order_by("pk")
                }
                refunded = refunded_quantities(locked_sale)
                remaining_quantities = {}
                for item in sale_items.values():
                    remaining = item.quantity - refunded.get(item.id, ZERO)
                    if remaining < ZERO:
                        raise PosError("Existing refunds exceed the sold quantity.")
                    remaining_quantities[item.id] = remaining

                subtotal = ZERO
                tax_amount = ZERO
                discount_amount = ZERO
                lines = []
                for sale_item_id in sorted(requested):
                    row = requested[sale_item_id]
                    item = sale_items.get(sale_item_id)
                    if item is None:
                        raise PosError("One of the refund lines is not part of this sale.")
                    remaining = remaining_quantities[item.id]
                    if row["quantity"] > remaining:
                        raise PosError(
                            f"Only {remaining:.2f} of {item.description} remain refundable."
                        )
                    remaining_quantities[item.id] -= row["quantity"]
                    share = item.quantity and (row["quantity"] / item.quantity) or ZERO
                    line_subtotal = money(item.line_total * share)
                    line_discount = ZERO
                    if locked_sale.subtotal and locked_sale.discount_amount:
                        line_discount = money(
                            locked_sale.discount_amount * line_subtotal / locked_sale.subtotal
                        )
                    line_supply = money(line_subtotal - line_discount)
                    line_tax = money(line_supply * (item.tax_rate or ZERO) / HUNDRED)
                    subtotal += line_subtotal
                    discount_amount += line_discount
                    tax_amount += line_tax
                    lines.append(
                        {
                            "item": item,
                            "quantity": row["quantity"],
                            "restock": row["restock"],
                            "unit_price": item.unit_price,
                            "tax_rate": item.tax_rate or ZERO,
                            "line_total": line_subtotal,
                            "line_tax": line_tax,
                            "discount_share": line_discount,
                        }
                    )
                subtotal = money(subtotal)
                discount_amount = money(discount_amount)
                tax_amount = money(tax_amount)
                total = money(subtotal - discount_amount + tax_amount)
                refundable = money(locked_sale.total_amount - locked_sale.refunded_amount)
                if refundable < ZERO:
                    raise PosError("Existing refunds exceed the sale total.")
                if total > refundable:
                    raise PosError(
                        f"The refund total {total:.2f} exceeds the remaining refundable amount {refundable:.2f}."
                    )
                if total <= ZERO:
                    raise PosError("There is nothing left to refund on this sale.")

                product_ids = sorted(
                    {
                        line["item"].product_id
                        for line in lines
                        if line["restock"]
                        and line["item"].product_id is not None
                        and line["item"].product.type != "service"
                    }
                )
                products = {
                    product.id: product
                    for product in Product.objects.select_for_update()
                    .filter(id__in=product_ids)
                    .order_by("pk")
                }
                refund = PosRefund.objects.create(
                    refund_number=next_sequence("RFD", "pos_refunds", "refund_number"),
                    sale=locked_sale,
                    session=locked_session,
                    operator=operator,
                    method=tender.code,
                    reference=reference,
                    idempotency_key=key,
                    reason=reason,
                    subtotal=subtotal,
                    discount_amount=discount_amount,
                    tax_amount=tax_amount,
                    total_amount=total,
                    refunded_by=cashier_id,
                    created_at=refunded_at,
                )
                PosRefundItem.objects.bulk_create(
                    [
                        PosRefundItem(
                            refund=refund,
                            sale_item=line["item"],
                            description=line["item"].description,
                            quantity=line["quantity"],
                            unit_price=line["unit_price"],
                            tax_rate=line["tax_rate"],
                            line_total=line["line_total"],
                            restock=line["restock"],
                        )
                        for line in lines
                    ]
                )

                for line in lines:
                    product = products.get(line["item"].product_id)
                    if not line["restock"] or product is None or product.type == "service":
                        continue
                    before = product.current_stock or ZERO
                    after = before + line["quantity"]
                    product.current_stock = after
                    product.stock = int(after)
                    product.updated_by = cashier_id
                    product.save(
                        update_fields=["current_stock", "stock", "updated_by", "updated_at"]
                    )
                    StockMovement.objects.create(
                        product_id=product.id,
                        movement_type="return_in",
                        quantity=line["quantity"],
                        quantity_before=before,
                        quantity_after=after,
                        reference_type="pos_refund",
                        reference_id=refund.id,
                        reference_number=refund.refund_number,
                        unit_price=line["unit_price"],
                        total_value=line["line_total"],
                        notes=f"Refund {refund.refund_number} of {locked_sale.sale_number}",
                        created_by=cashier_id,
                        created_at=refunded_at,
                    )

                locked_sale.refunded_amount = money(locked_sale.refunded_amount + total)
                locked_sale.save(update_fields=["refunded_amount"])

                from apps.pos import accounting

                journal = accounting.post_refund(refund, user_id=cashier_id)
                _audit(
                    "pos.refund",
                    user_id=cashier_id,
                    table_name="pos_refunds",
                    record_id=refund.id,
                    new_data={
                        "refund_number": refund.refund_number,
                        "sale_number": locked_sale.sale_number,
                        "session_id": locked_session.id,
                        "actor_user_id": user_id,
                        "method": tender.code,
                        "total": str(total),
                        "reason": reason,
                        "journal_entry": journal.entry_number,
                    },
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
            break
        except IntegrityError:
            if attempt == 0:
                existing = PosRefund.objects.filter(idempotency_key=key).first()
                if existing is not None:
                    if existing.sale_id == sale.pk and existing.session_id == session.pk:
                        return existing
                    raise PosError(
                        "This refund key was already used for a different sale or session."
                    )
            raise

    from apps.core.etims import enqueue_refund

    _queue(enqueue_refund, refund, user_id)
    return refund


# ---------------------------------------------------------------------------
# Cash-up
# ---------------------------------------------------------------------------
def session_summary(session: PosSession) -> dict:
    methods = method_map(enabled_only=False)
    used = set(methods)
    by_method = {code: ZERO for code in used}

    for row in PosPayment.objects.filter(
        sale__session=session, sale__status="completed"
    ).values("method", "amount"):
        code = row["method"]
        used.add(code)
        by_method[code] = by_method.get(code, ZERO) + row["amount"]

    refunds = list(
        PosRefund.objects.filter(session=session).values("method", "total_amount")
    )
    for row in refunds:
        code = row["method"]
        used.add(code)
        by_method[code] = by_method.get(code, ZERO) - row["total_amount"]

    sales = list(
        PosSale.objects.filter(session=session, status="completed").values(
            "subtotal",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "amount_paid",
            "change_amount",
        )
    )
    cash_codes = {code for code, tender in methods.items() if tender.is_cash}
    change_total = money(sum((row["change_amount"] for row in sales), ZERO))
    for code in cash_codes:
        by_method[code] = by_method.get(code, ZERO) - change_total
    gross = money(sum((row["total_amount"] for row in sales), ZERO))
    refund_total = money(sum((row["total_amount"] for row in refunds), ZERO))
    cash = money(sum((by_method.get(code, ZERO) for code in cash_codes), ZERO))
    return {
        "count": len(sales),
        "subtotal": money(sum((row["subtotal"] for row in sales), ZERO)),
        "discounts": money(sum((row["discount_amount"] for row in sales), ZERO)),
        "tax": money(sum((row["tax_amount"] for row in sales), ZERO)),
        "gross": gross,
        "paid": money(sum((row["amount_paid"] for row in sales), ZERO)),
        "change": money(sum((row["change_amount"] for row in sales), ZERO)),
        "refund_count": len(refunds),
        "refunds": refund_total,
        "net": money(gross - refund_total),
        "by_method": {code: money(value) for code, value in by_method.items()},
        "cash": cash,
        "expected_cash": money((session.opening_float or ZERO) + cash),
    }


# ---------------------------------------------------------------------------
# Shift lifecycle and catalogue lookup
# ---------------------------------------------------------------------------
def open_session(
    *,
    terminal_name,
    opening_float,
    notes,
    user_id: int,
    ip_address="",
    user_agent="",
) -> PosSession:
    terminal = (terminal_name or "").strip()[:100] or "Main Terminal"
    opening = money(_decimal(opening_float, "Opening float"))
    if opening < ZERO:
        raise PosError("The opening float cannot be negative.")
    now = timezone.now()
    with transaction.atomic():
        tenant = current_tenant()
        if tenant is not None and tenant is not ALL_TENANTS:
            from apps.saas.models import Tenant

            Tenant.objects.select_for_update().get(pk=tenant.pk)
        if (
            PosSession.objects.select_for_update()
            .filter(status="open", opened_by=user_id)
            .order_by("pk")
            .first()
            is not None
        ):
            raise PosError("You already have an open session. Close it first.")
        if (
            PosSession.objects.select_for_update()
            .filter(status="open", terminal_name__iexact=terminal)
            .order_by("pk")
            .first()
            is not None
        ):
            raise PosError(f"{terminal} already has an open session.")
        session = PosSession.objects.create(
            session_number=next_sequence("SES", "pos_sessions", "session_number"),
            terminal_name=terminal,
            opened_by=user_id,
            opened_at=now,
            opening_float=opening,
            notes=(notes or "").strip(),
            status="open",
        )
        PosSessionOperator.objects.create(
            session=session,
            user_id=user_id,
            joined_at=now,
            last_seen_at=now,
            joined_by=user_id,
        )
        _audit(
            "pos.session.open",
            user_id=user_id,
            table_name="pos_sessions",
            record_id=session.id,
            new_data={
                "session_number": session.session_number,
                "terminal_name": terminal,
                "opening_float": str(opening),
            },
            ip_address=ip_address,
            user_agent=user_agent,
        )
    return session


def operator_users() -> list[dict]:
    """Active users who hold a POS PIN and may take sales."""
    pin_ids = list(PosCashierPin.objects.values_list("user_id", flat=True))
    if not pin_ids:
        return []
    rows = []
    for user in User.objects.filter(status="active", id__in=pin_ids).order_by(
        "first_name", "last_name", "email"
    ):
        if not get_access(user).can("pos", "create"):
            continue
        rows.append(
            {
                "id": user.id,
                "name": user.get_full_name() or user.email,
                "email": user.email,
            }
        )
    return rows


def lookup_product(code):
    """Find a sellable product by barcode, then by SKU."""
    value = (code or "").strip()[:64]
    if not value:
        return None
    product = Product.objects.filter(status="active", barcode=value).first()
    if product is None:
        product = Product.objects.filter(
            status="active", product_code__iexact=value
        ).first()
    if product is None:
        return None
    stock = product.current_stock or ZERO
    if product.type == "service":
        display_stock = "Service"
    else:
        display_stock = f"{stock:.2f} {product.unit or 'units'}"
    return {
        "id": product.id,
        "name": product.name,
        "code": product.product_code,
        "barcode": product.barcode or "",
        "price": str(money(product.unit_price)),
        "tax": str(product.tax_rate or ZERO),
        "stock": str(money(stock)),
        "type": product.type or "product",
        "unit": product.unit or "pcs",
        "category_id": product.category_id,
        "display_stock": display_stock,
    }


def _json_safe(value):
    if isinstance(value, Decimal):
        return str(money(value))
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def _shift_payload(session, summary, breakdown, counted_cash, variance, notes, closed_by):
    return _json_safe(
        {
            "session": {
                "id": session.id,
                "session_number": session.session_number,
                "terminal_name": session.terminal_name,
                "opened_by": session.opened_by,
                "opened_at": session.opened_at,
                "closed_by": closed_by,
                "closed_at": session.closed_at,
                "opening_float": session.opening_float,
                "status": session.status,
            },
            "summary": summary,
            "operators": breakdown,
            "cash_up": {
                "expected_cash": summary["expected_cash"],
                "counted_cash": counted_cash,
                "variance": variance,
                "balanced": variance == ZERO,
                "notes": notes,
            },
        }
    )


def close_session(
    session: PosSession,
    *,
    user_id: int,
    counted_cash,
    notes="",
    ip_address="",
    user_agent="",
) -> PosShiftReport:
    if session.status != "open":
        raise PosError("This till session is already closed.")
    counted = money(_decimal(counted_cash, "Counted cash"))
    if counted < ZERO:
        raise PosError("Counted cash cannot be negative.")
    now = timezone.now()
    with transaction.atomic():
        locked = PosSession.objects.select_for_update().get(pk=session.pk)
        if locked.status != "open":
            raise PosError("This till session is already closed.")
        summary = session_summary(locked)
        breakdown = operator_breakdown(locked)
        variance = money(counted - summary["expected_cash"])
        for row in PosSessionOperator.objects.select_for_update().filter(
            session=locked, left_at__isnull=True
        ):
            _end_operator_row(row, actor_id=user_id, reason="session_close", now=now)
        note = (notes or "").strip()
        locked.closed_by = user_id
        locked.closed_at = now
        locked.closing_float = counted
        locked.expected_cash = summary["expected_cash"]
        locked.cash_variance = variance
        locked.status = "closed"
        if note:
            locked.notes = f"{locked.notes}\nClose: {note}".strip() if locked.notes else note
        locked.save(
            update_fields=[
                "closed_by",
                "closed_at",
                "closing_float",
                "expected_cash",
                "cash_variance",
                "status",
                "notes",
            ]
        )
        payload = _shift_payload(
            locked, summary, breakdown, counted, variance, note, user_id
        )
        report = PosShiftReport.objects.create(
            session=locked,
            opened_at=locked.opened_at,
            closed_at=now,
            opened_by=locked.opened_by,
            closed_by=user_id,
            opening_float=locked.opening_float or ZERO,
            expected_cash=summary["expected_cash"],
            counted_cash=counted,
            variance=variance,
            payload=payload,
            created_at=now,
        )
        _audit(
            "pos.session.close",
            user_id=user_id,
            table_name="pos_sessions",
            record_id=locked.id,
            new_data={
                "session_number": locked.session_number,
                "expected_cash": str(summary["expected_cash"]),
                "counted_cash": str(counted),
                "variance": str(variance),
                "report_id": report.id,
            },
            ip_address=ip_address,
            user_agent=user_agent,
        )
    return report
