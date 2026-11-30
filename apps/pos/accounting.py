"""Balanced, mandatory double-entry postings for POS sales, refunds and voids."""

from __future__ import annotations

from decimal import Decimal

from django.utils import timezone

from apps.accounts.services import AccountingError, journal_number, post_entry
from apps.core.models import ChartOfAccount, JournalEntry, JournalEntryLine
from apps.core.services import get_company_settings
from apps.pos.models import PosPaymentMethod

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


def method_lookup(code: str) -> PosPaymentMethod | None:
    return PosPaymentMethod.objects.filter(code=code).first()


def _tender_account(method: PosPaymentMethod, mapping: dict[str, str]) -> str:
    code = (method.account_code or "").strip()
    if code:
        return code
    if method.is_cash:
        return mapping["cash"]
    if method.is_credit:
        return mapping["receivable"]
    raise AccountingError(
        f"Tender {method.label} ({method.code}) requires an account code."
    )


def _tender_row(method_code: str, mapping: dict[str, str]) -> str:
    method = method_lookup(method_code)
    if method is None:
        raise AccountingError(f"Unknown POS tender mapping: {method_code}")
    return _tender_account(method, mapping)


def post_sale(sale, *, user_id: int | None = None) -> JournalEntry:
    """Post a completed POS sale: tenders and receivables against revenue/VAT."""
    if sale.status != "completed":
        raise AccountingError("Only completed POS sales can be posted.")
    return _post_sale_document(sale, user_id=user_id)


def _post_sale_document(sale, *, user_id: int | None = None) -> JournalEntry:
    """Build the sale journal, including for an audited legacy-void backfill."""
    mapping = account_mapping()
    payment_rows = []
    for payment in sale.payments.all():
        amount = money(payment.amount)
        if amount <= ZERO:
            continue
        method = method_lookup(payment.method)
        if method is None:
            raise AccountingError(f"Unknown POS tender mapping: {payment.method}")
        payment_rows.append(
            {
                "amount": amount,
                "method": method,
                "account": _tender_account(method, mapping),
            }
        )
    if not payment_rows:
        raise AccountingError("A POS sale must have a payment before it can be posted.")

    cash_payments = [row for row in payment_rows if row["method"].is_cash]
    change = money(sale.change_amount)

    lines: list[tuple[str, Decimal, Decimal, str]] = []
    for row in payment_rows:
        if row["method"].is_cash:
            continue
        lines.append(
            (
                row["account"],
                row["amount"],
                ZERO,
                f"{row['method'].label} received",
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
                    f"{row['method'].label} received",
                )
            )
    if remaining_change:
        raise AccountingError("POS change exceeds the cash tendered.")

    total = money(sale.total_amount)
    if total <= ZERO:
        raise AccountingError("A POS sale total must be greater than zero.")
    debit_total = money(sum((line[1] for line in lines), ZERO))
    if debit_total != total:
        raise AccountingError(
            f"POS tenders {debit_total} do not match sale total {total}."
        )

    tax = money(sale.tax_amount)
    if tax < ZERO or tax > total:
        raise AccountingError("POS tax must be between zero and the sale total.")
    revenue = money(total - tax)
    if revenue:
        lines.append((mapping["sales"], ZERO, revenue, "POS sales revenue"))
    if tax:
        lines.append((mapping["vat"], ZERO, tax, "POS output VAT"))
    return post_entry(
        entry_number=journal_number("POS", sale.sale_number),
        entry_date=timezone.localtime(sale.created_at).date(),
        description=f"POS sale {sale.sale_number} · {sale.session.terminal_name}",
        reference=sale.sale_number,
        lines=lines,
        user_id=user_id,
    )


def reverse_sale(sale, *, user_id: int | None = None) -> JournalEntry:
    """Reverse the original posted sale entry when a sale is voided."""
    original_number = journal_number("POS", sale.sale_number)
    original = JournalEntry.objects.filter(entry_number=original_number).first()
    if original is None:
        # Older releases allowed completed sales without a journal. Rebuild the
        # missing original from the immutable sale, then reverse it in the same
        # transaction so the net ledger effect of the void remains zero.
        _post_sale_document(sale, user_id=user_id)
        original = JournalEntry.objects.filter(entry_number=original_number).first()
    if original is None or original.status != "posted":
        raise AccountingError(
            f"Cannot void {sale.sale_number}: its original POS journal is not posted."
        )
    reversal = JournalEntry.objects.filter(
        entry_number=journal_number("POSV", sale.sale_number)
    ).first()
    if reversal is not None:
        if reversal.status != "posted":
            raise AccountingError("The POS void journal is not posted.")
        return reversal

    original_lines = list(
        JournalEntryLine.objects.filter(journal_entry_id=original.id).order_by("id")
    )
    account_ids = {line.account_id for line in original_lines}
    accounts = {
        row.id: row
        for row in ChartOfAccount.objects.filter(id__in=account_ids).order_by("id")
    }
    if len(accounts) != len(account_ids):
        raise AccountingError("One or more original POS journal accounts are missing.")
    lines = []
    for row in original_lines:
        account = accounts[row.account_id]
        debit = row.amount if row.entry_type == "credit" else ZERO
        credit = row.amount if row.entry_type == "debit" else ZERO
        lines.append((account.account_code, debit, credit, f"Void of {sale.sale_number}"))
    return post_entry(
        entry_number=journal_number("POSV", sale.sale_number),
        entry_date=timezone.localdate(),
        description=f"Void POS sale {sale.sale_number}",
        reference=sale.sale_number,
        lines=lines,
        user_id=user_id,
    )


def post_refund(refund, *, user_id: int | None = None) -> JournalEntry:
    """Post a refund: sales returns and VAT against the refund tender."""
    mapping = account_mapping()
    total = money(refund.total_amount)
    if total <= ZERO:
        raise AccountingError("A POS refund total must be greater than zero.")
    tax = money(refund.tax_amount)
    if tax < ZERO or tax > total:
        raise AccountingError("POS refund tax must be between zero and the refund total.")
    net = money(total - tax)
    method = method_lookup(refund.method)
    if method is None:
        raise AccountingError(f"Unknown POS tender mapping: {refund.method}")
    if method.is_credit:
        raise AccountingError("Refunds cannot be posted to a customer account.")
    account = _tender_account(method, mapping)
    lines = []
    if net:
        lines.append((mapping["refund"], net, ZERO, f"Refund {refund.refund_number}"))
    if tax:
        lines.append((mapping["vat"], tax, ZERO, f"VAT reversal {refund.refund_number}"))
    lines.append((account, ZERO, total, f"{method.label} refund"))
    return post_entry(
        entry_number=journal_number("POSR", refund.refund_number),
        entry_date=timezone.localtime(refund.created_at).date(),
        description=f"POS refund {refund.refund_number} · {refund.sale.sale_number}",
        reference=refund.refund_number,
        lines=lines,
        user_id=user_id,
    )


def mapping_context() -> dict:
    """Values for the settings screen: accounts plus current mappings."""
    mapping = account_mapping()
    accounts = list(
        ChartOfAccount.objects.filter(status="active").order_by("account_code")
    )
    return {"mapping": mapping, "accounts": accounts}


def validate_mapping(mapping: dict[str, str]) -> list[str]:
    """Return missing/inactive general accounts and invalid enabled tender maps."""
    codes = {str(value or "").strip() for value in mapping.values()}
    methods = list(PosPaymentMethod.objects.filter(enabled=True))
    for method in methods:
        code = (method.account_code or "").strip()
        if code:
            codes.add(code)
    codes.discard("")
    statuses = dict(
        ChartOfAccount.objects.filter(account_code__in=codes).values_list(
            "account_code", "status"
        )
    )
    active_codes = {code for code, status in statuses.items() if status == "active"}
    errors = []
    for code in sorted(codes - active_codes):
        state = "inactive" if code in statuses else "missing"
        errors.append(f"{code} ({state})")
    for method in methods:
        if method.is_cash or method.is_credit:
            continue
        code = (method.account_code or "").strip()
        if not code:
            errors.append(
                f"{method.label} ({method.code}): non-cash account code required"
            )
        elif code not in active_codes and not any(
            error.startswith(f"{code} (") for error in errors
        ):
            errors.append(f"{method.label} ({method.code}): {code} is not active")
    return sorted(set(errors))


__all__ = [
    "account_mapping",
    "mapping_context",
    "post_refund",
    "post_sale",
    "reverse_sale",
    "validate_mapping",
]
