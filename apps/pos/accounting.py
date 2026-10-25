"""Balanced double-entry postings for POS sales, refunds and voids.

Account mapping is stored in workspace settings and on each tender type, so a
workspace can point POS activity at its own chart of accounts without code
changes. Posting is best-effort: a missing chart of accounts never blocks a
sale, but every created entry is validated to balance before it is written.
"""

from __future__ import annotations

import logging
from decimal import Decimal

from django.utils import timezone

from apps.core.models import ChartOfAccount, JournalEntry, JournalEntryLine
from apps.core.services import get_company_settings
from apps.pos.models import PosPaymentMethod

logger = logging.getLogger(__name__)

ZERO = Decimal("0.00")
CENT = Decimal("0.01")

DEFAULT_MAPPING = {
    "sales": "4000",
    "vat": "2100",
    "receivable": "1100",
    "refund": "4000",
    "cash": "1000",
}


def money(value) -> Decimal:
    return (value or ZERO).quantize(CENT)


def account_mapping() -> dict[str, str]:
    values = get_company_settings()
    mapping = {}
    for key, default in DEFAULT_MAPPING.items():
        mapping[key] = (values.get(f"pos_{key}_account") or default).strip() or default
    return mapping


def _accounts(codes: set[str]) -> dict[str, ChartOfAccount]:
    if not codes:
        return {}
    return {
        row.account_code: row
        for row in ChartOfAccount.objects.filter(account_code__in=codes)
    }


def _post(
    *,
    entry_number: str,
    entry_date,
    description: str,
    reference: str,
    lines: list[tuple[str, Decimal, Decimal, str]],
    user_id: int | None,
) -> JournalEntry | None:
    """Write a balanced, posted journal entry.

    Returns ``None`` when the chart of accounts does not cover the mapping;
    callers treat accounting as an enhancement, not a sale precondition.
    """
    cleaned = []
    debit_total = ZERO
    credit_total = ZERO
    for code, debit, credit, memo in lines:
        debit = money(debit)
        credit = money(credit)
        if debit < ZERO or credit < ZERO:
            return None
        if debit and credit:
            return None
        if debit:
            debit_total += debit
        if credit:
            credit_total += credit
        if debit or credit:
            cleaned.append((code, debit, credit, memo))
    if not cleaned or money(debit_total) != money(credit_total):
        return None
    if money(debit_total) <= ZERO:
        return None
    codes = {line[0] for line in cleaned}
    accounts = _accounts(codes)
    if len(accounts) != len(codes):
        logger.warning("POS journal skipped: missing accounts %s", sorted(codes - set(accounts)))
        return None
    if JournalEntry.objects.filter(entry_number=entry_number).exists():
        return None
    now = timezone.now()
    entry = JournalEntry.objects.create(
        entry_number=entry_number,
        entry_date=entry_date,
        description=description,
        reference=reference,
        status="posted",
        created_by=user_id or 0,
        created_at=now,
        posted_at=now,
        posted_by=user_id,
    )
    for code, debit, credit, memo in cleaned:
        account = accounts[code]
        if debit:
            JournalEntryLine.objects.create(
                journal_entry_id=entry.id,
                account_id=account.id,
                entry_type="debit",
                amount=debit,
                description=memo,
                created_at=now,
            )
            account.current_balance = money((account.current_balance or ZERO) + debit)
        if credit:
            JournalEntryLine.objects.create(
                journal_entry_id=entry.id,
                account_id=account.id,
                entry_type="credit",
                amount=credit,
                description=memo,
                created_at=now,
            )
            account.current_balance = money((account.current_balance or ZERO) - credit)
        account.save(update_fields=["current_balance"])
    return entry


def _tender_accounts() -> dict[str, str]:
    mapping = account_mapping()
    rows = {}
    for method in PosPaymentMethod.objects.all():
        code = (method.account_code or "").strip()
        if method.is_credit:
            code = code or mapping["receivable"]
        rows[method.code] = code or mapping["cash"]
    return rows


def _tender_row(method_code: str, mapping: dict[str, str]) -> str:
    accounts = _tender_accounts()
    return accounts.get(method_code) or mapping["cash"]


def post_sale(sale, *, user_id: int | None = None) -> JournalEntry | None:
    """Post a completed POS sale: tenders and receivables against revenue/VAT."""
    if sale.status != "completed":
        return None
    mapping = account_mapping()
    payment_rows = []
    for payment in sale.payments.all():
        amount = money(payment.amount)
        if amount <= ZERO:
            continue
        method = method_lookup(payment.method)
        payment_rows.append(
            {
                "amount": amount,
                "method": method,
                "account": _tender_row(payment.method, mapping),
            }
        )
    if not payment_rows:
        return None

    cash_payments = [row for row in payment_rows if row["method"] and row["method"].is_cash]
    change = money(sale.change_amount)

    lines: list[tuple[str, Decimal, Decimal, str]] = []
    for row in payment_rows:
        if row["method"] and row["method"].is_cash:
            continue
        lines.append(
            (
                row["account"],
                row["amount"],
                ZERO,
                f"{row['method'].label if row['method'] else 'Tender'} received",
            )
        )
    remaining_change = change
    for row in cash_payments:
        amount = row["amount"]
        if remaining_change:
            reduction = min(amount, remaining_change)
            amount = money(amount - reduction)
            remaining_change = money(remaining_change - reduction)
        if amount:
            lines.append(
                (
                    row["account"],
                    amount,
                    ZERO,
                    f"{row['method'].label if row['method'] else 'Cash'} received",
                )
            )
    if remaining_change:
        return None

    total = money(sale.total_amount)
    debit_total = money(sum((line[1] for line in lines), ZERO))
    if debit_total != total:
        logger.warning(
            "POS journal skipped for %s: tenders %s do not match total %s",
            sale.sale_number,
            debit_total,
            total,
        )
        return None

    tax = money(sale.tax_amount)
    revenue = money(total - tax)
    lines.append((mapping["sales"], ZERO, revenue, "POS sales revenue"))
    if tax:
        lines.append((mapping["vat"], ZERO, tax, "POS output VAT"))
    return _post(
        entry_number=f"POS-{sale.sale_number}",
        entry_date=timezone.localtime(sale.created_at).date(),
        description=f"POS sale {sale.sale_number} · {sale.session.terminal_name}",
        reference=sale.sale_number,
        lines=lines,
        user_id=user_id,
    )


def reverse_sale(sale, *, user_id: int | None = None) -> JournalEntry | None:
    """Reverse the original sale entry when a sale is voided."""
    original = JournalEntry.objects.filter(entry_number=f"POS-{sale.sale_number}").first()
    if original is None:
        return None
    if JournalEntry.objects.filter(entry_number=f"POSV-{sale.sale_number}").exists():
        return None
    lines = []
    for row in JournalEntryLine.objects.filter(journal_entry_id=original.id):
        account = ChartOfAccount.objects.filter(pk=row.account_id).first()
        if account is None:
            return None
        debit = row.amount if row.entry_type == "credit" else ZERO
        credit = row.amount if row.entry_type == "debit" else ZERO
        lines.append((account.account_code, debit, credit, f"Void of {sale.sale_number}"))
    return _post(
        entry_number=f"POSV-{sale.sale_number}",
        entry_date=timezone.localdate(),
        description=f"Void POS sale {sale.sale_number}",
        reference=sale.sale_number,
        lines=lines,
        user_id=user_id,
    )


def post_refund(refund, *, user_id: int | None = None) -> JournalEntry | None:
    """Post a refund: sales returns and VAT against the refund tender."""
    mapping = account_mapping()
    total = money(refund.total_amount)
    if total <= ZERO:
        return None
    tax = money(refund.tax_amount)
    net = money(total - tax)
    method = method_lookup(refund.method)
    account = _tender_row(refund.method, mapping)
    if method and method.is_credit:
        return None
    lines = [
        (mapping["refund"], net, ZERO, f"Refund {refund.refund_number}"),
        (mapping["vat"], tax, ZERO, f"VAT reversal {refund.refund_number}"),
        (account, ZERO, total, f"{method.label if method else refund.method} refund"),
    ]
    return _post(
        entry_number=f"POSR-{refund.refund_number}",
        entry_date=timezone.localtime(refund.created_at).date(),
        description=f"POS refund {refund.refund_number} · {refund.sale.sale_number}",
        reference=refund.refund_number,
        lines=lines,
        user_id=user_id,
    )


def method_lookup(code: str) -> PosPaymentMethod | None:
    return PosPaymentMethod.objects.filter(code=code).first()


def mapping_context() -> dict:
    """Values for the settings screen: accounts plus current mappings."""
    mapping = account_mapping()
    accounts = list(
        ChartOfAccount.objects.filter(status="active").order_by("account_code")
    )
    return {"mapping": mapping, "accounts": accounts}


def validate_mapping(mapping: dict[str, str]) -> list[str]:
    codes = {value for value in mapping.values() if value}
    known = set(
        ChartOfAccount.objects.filter(account_code__in=codes).values_list(
            "account_code", flat=True
        )
    )
    return sorted(codes - known)


__all__ = [
    "account_mapping",
    "mapping_context",
    "post_refund",
    "post_sale",
    "reverse_sale",
    "validate_mapping",
]
