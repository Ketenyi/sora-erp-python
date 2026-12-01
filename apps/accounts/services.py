"""Transactional, idempotent double-entry posting helpers."""

from __future__ import annotations

import hashlib
from decimal import Decimal, ROUND_HALF_UP

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.models import ChartOfAccount, JournalEntry, JournalEntryLine
from apps.core.services import get_company_settings

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


class AccountingError(ValueError):
    """Raised when a business document cannot be posted safely."""


def money(value) -> Decimal:
    return (value or ZERO).quantize(CENT, rounding=ROUND_HALF_UP)


def journal_number(prefix: str, document_number: str) -> str:
    """Build a deterministic journal number within the 50-character field.

    Normal document numbers keep their readable ``PREFIX-number`` form. Long
    numbers receive a hash suffix so truncation cannot make two documents
    collide.
    """
    prefix = str(prefix or "").strip()
    document_number = str(document_number or "").strip()
    if not prefix or not document_number:
        raise AccountingError("A journal prefix and document number are required.")
    readable = f"{prefix}-{document_number}"
    if len(readable) <= 50:
        return readable
    suffix = "-" + hashlib.sha256(document_number.encode("utf-8")).hexdigest()[:12]
    keep = 50 - len(prefix) - len(suffix)
    if keep < 1:
        raise AccountingError("The journal prefix is too long.")
    return f"{prefix}{document_number[:keep]}{suffix}"


def _setting(mapping: dict, key: str, default: str) -> str:
    return str(mapping.get(key) or default).strip() or default


def billing_mapping() -> dict[str, str]:
    values = get_company_settings()
    return {
        "receivable": _setting(values, "billing_receivable_account", "1100"),
        "revenue": _setting(values, "billing_revenue_account", "4000"),
        "vat": _setting(values, "billing_vat_account", "2100"),
        "cash": _setting(values, "billing_cash_account", "1000"),
        "bank": _setting(values, "billing_bank_account", "1000"),
    }


def _clean_lines(lines) -> list[tuple[str, Decimal, Decimal, str]]:
    cleaned = []
    debit_total = ZERO
    credit_total = ZERO
    for code, debit, credit, memo in lines:
        code = str(code or "").strip()
        debit = money(debit)
        credit = money(credit)
        if not code or debit < ZERO or credit < ZERO or (debit and credit):
            raise AccountingError("Journal lines must use an account and one positive side.")
        if debit:
            debit_total += debit
        if credit:
            credit_total += credit
        if debit or credit:
            cleaned.append((code, debit, credit, str(memo or "")))
    if not cleaned or money(debit_total) != money(credit_total) or debit_total <= ZERO:
        raise AccountingError("The journal entry must be balanced and greater than zero.")
    return cleaned


def _aggregate_lines(lines) -> dict[str, tuple[Decimal, Decimal]]:
    totals: dict[str, tuple[Decimal, Decimal]] = {}
    for code, debit, credit, _memo in lines:
        current_debit, current_credit = totals.get(code, (ZERO, ZERO))
        totals[code] = (money(current_debit + debit), money(current_credit + credit))
    return totals


def _locked_accounts(codes: set[str]) -> dict[str, ChartOfAccount]:
    accounts = {
        row.account_code: row
        for row in ChartOfAccount.objects.select_for_update()
        .filter(account_code__in=codes, status="active")
        .order_by("pk")
    }
    missing = sorted(codes - set(accounts))
    if missing:
        raise AccountingError(
            "Missing or inactive accounting mapping(s): " + ", ".join(missing)
        )
    return accounts


def _validated_existing(
    entry: JournalEntry,
    *,
    cleaned,
    entry_date,
    reference: str,
) -> JournalEntry:
    """Reject a deterministic-number collision instead of silently accepting it."""
    expected = _aggregate_lines(cleaned)
    actual: dict[str, tuple[Decimal, Decimal]] = {}
    lines = list(JournalEntryLine.objects.filter(journal_entry_id=entry.id))
    accounts = {
        account.id: account
        for account in ChartOfAccount.objects.filter(
            id__in={line.account_id for line in lines}
        )
    }
    for line in lines:
        account = accounts.get(line.account_id)
        if account is None:
            raise AccountingError(
                f"Journal entry {entry.entry_number} references a missing or "
                "inaccessible account."
            )
        code = account.account_code
        debit, credit = actual.get(code, (ZERO, ZERO))
        if line.entry_type == "debit":
            debit += line.amount
        elif line.entry_type == "credit":
            credit += line.amount
        else:
            raise AccountingError(
                f"Journal entry {entry.entry_number} contains an invalid line type."
            )
        actual[code] = (money(debit), money(credit))
    if (
        entry.status != "posted"
        or entry.entry_date != entry_date
        or (entry.reference or "") != (reference or "")
        or actual != expected
    ):
        raise AccountingError(
            f"Journal entry {entry.entry_number} already exists but does not match "
            "the expected posted document."
        )
    return entry


def post_entry(
    *,
    entry_number: str,
    entry_date,
    description: str,
    reference: str,
    lines,
    user_id: int | None,
) -> JournalEntry:
    """Create a balanced posted journal exactly once for a deterministic number.

    All account rows are locked in primary-key order before balances change.
    Any failed line or balance write rolls back the journal header as well.
    """
    entry_number = str(entry_number or "").strip()
    if not entry_number or len(entry_number) > 50:
        raise AccountingError("A journal entry number of at most 50 characters is required.")
    cleaned = _clean_lines(lines)
    codes = {line[0] for line in cleaned}
    try:
        with transaction.atomic():
            existing = JournalEntry.objects.filter(entry_number=entry_number).first()
            if existing is not None:
                return _validated_existing(
                    existing,
                    cleaned=cleaned,
                    entry_date=entry_date,
                    reference=reference,
                )
            accounts = _locked_accounts(codes)
            # A concurrent request may have committed while this request waited
            # for the account locks.
            existing = JournalEntry.objects.filter(entry_number=entry_number).first()
            if existing is not None:
                return _validated_existing(
                    existing,
                    cleaned=cleaned,
                    entry_date=entry_date,
                    reference=reference,
                )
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
                    account.current_balance = money(
                        (account.current_balance or ZERO) + debit
                    )
                if credit:
                    JournalEntryLine.objects.create(
                        journal_entry_id=entry.id,
                        account_id=account.id,
                        entry_type="credit",
                        amount=credit,
                        description=memo,
                        created_at=now,
                    )
                    account.current_balance = money(
                        (account.current_balance or ZERO) - credit
                    )
                account.save(update_fields=["current_balance"])
            return entry
    except IntegrityError:
        # The atomic block above has rolled back every partial write. A
        # concurrent winner is safe to return only when it matches exactly.
        existing = JournalEntry.objects.filter(entry_number=entry_number).first()
        if existing is None:
            raise
        return _validated_existing(
            existing,
            cleaned=cleaned,
            entry_date=entry_date,
            reference=reference,
        )


def post_existing_entry(entry: JournalEntry, *, user_id: int | None) -> JournalEntry:
    """Post a draft journal under a row lock, applying its balances once."""
    with transaction.atomic():
        locked = JournalEntry.objects.select_for_update().get(pk=entry.pk)
        if locked.status == "posted":
            return locked
        if locked.status != "draft":
            raise AccountingError("Only draft journal entries can be posted.")
        lines = list(JournalEntryLine.objects.filter(journal_entry_id=locked.id))
        if not lines:
            raise AccountingError("The journal entry has no lines.")
        if any(line.amount is None or line.amount <= ZERO for line in lines):
            raise AccountingError("Journal line amounts must be greater than zero.")
        debit_total = sum(
            (line.amount for line in lines if line.entry_type == "debit"), ZERO
        )
        credit_total = sum(
            (line.amount for line in lines if line.entry_type == "credit"), ZERO
        )
        if money(debit_total) != money(credit_total) or debit_total <= ZERO:
            raise AccountingError("The journal entry is not balanced.")
        account_ids = sorted({line.account_id for line in lines})
        accounts = {
            row.id: row
            for row in ChartOfAccount.objects.select_for_update()
            .filter(id__in=account_ids, status="active")
            .order_by("pk")
        }
        if len(accounts) != len(account_ids):
            raise AccountingError("One or more journal accounts are missing or inactive.")
        for line in lines:
            account = accounts[line.account_id]
            delta = line.amount if line.entry_type == "debit" else -line.amount
            account.current_balance = money((account.current_balance or ZERO) + delta)
            account.save(update_fields=["current_balance"])
        locked.status = "posted"
        locked.posted_at = timezone.now()
        locked.posted_by = user_id
        locked.save(update_fields=["status", "posted_at", "posted_by"])
        return locked


def post_invoice(invoice, *, user_id: int | None) -> JournalEntry | None:
    """Recognize an issued invoice in accounts receivable."""
    if invoice.status in {"draft", "cancelled"}:
        return None

    # POS credit sales are already recognized by the POS sale journal, which
    # includes the receivable leg. Posting INV-* again would double revenue.
    pos_sales = list(invoice.pos_sales.all())
    if pos_sales:
        entries = []
        for sale in pos_sales:
            entry = JournalEntry.objects.filter(
                entry_number=journal_number("POS", sale.sale_number)
            ).first()
            if entry is None or entry.status != "posted":
                raise AccountingError(
                    f"POS sale {sale.sale_number} accounting is missing; reconcile it "
                    "before taking a payment on this invoice."
                )
            entries.append(entry)
        return entries[0]

    total = money(invoice.total_amount)
    if total <= ZERO:
        raise AccountingError("An invoice total must be greater than zero.")
    mapping = billing_mapping()
    tax = money(invoice.tax_amount)
    revenue = money(total - tax)
    if revenue < ZERO:
        raise AccountingError("Invoice tax cannot exceed the invoice total.")
    lines = [(mapping["receivable"], total, ZERO, f"Invoice {invoice.invoice_number}")]
    if revenue:
        lines.append((mapping["revenue"], ZERO, revenue, "Invoice revenue"))
    if tax:
        lines.append((mapping["vat"], ZERO, tax, "Invoice output VAT"))
    return post_entry(
        entry_number=journal_number("INV", invoice.invoice_number),
        entry_date=invoice.invoice_date,
        description=f"Invoice {invoice.invoice_number}",
        reference=invoice.invoice_number,
        lines=lines,
        user_id=user_id,
    )


def post_payment(payment, *, user_id: int | None) -> JournalEntry:
    """Post a customer receipt against accounts receivable."""
    amount = money(payment.amount)
    if amount <= ZERO:
        raise AccountingError("A payment amount must be greater than zero.")
    mapping = billing_mapping()
    tender = mapping["cash"] if payment.payment_method == "cash" else mapping["bank"]
    return post_entry(
        entry_number=journal_number("PAY", payment.payment_number),
        entry_date=payment.payment_date,
        description=f"Customer payment {payment.payment_number}",
        reference=payment.reference_number or payment.payment_number,
        lines=[
            (tender, amount, ZERO, "Payment received"),
            (mapping["receivable"], ZERO, amount, "Receivable settled"),
        ],
        user_id=user_id,
    )


__all__ = [
    "AccountingError",
    "billing_mapping",
    "journal_number",
    "money",
    "post_entry",
    "post_existing_entry",
    "post_invoice",
    "post_payment",
]
