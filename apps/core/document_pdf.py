"""Printable quotations and invoices shared by the sales and billing modules."""

from __future__ import annotations

import html
import io
import re
from decimal import Decimal

from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#1e293b")
GOLD = colors.HexColor("#c9a227")
SLATE = colors.HexColor("#64748b")
LIGHT = colors.HexColor("#e2e8f0")
PAPER = colors.HexColor("#f8fafc")
DANGER = colors.HexColor("#b91c1c")

PAGE_WIDTH, PAGE_HEIGHT = A4
LEFT_MARGIN = 18 * mm
RIGHT_MARGIN = 18 * mm
CONTENT_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN


def _money(value, currency: str) -> str:
    try:
        amount = Decimal(str(value or "0"))
    except Exception:
        amount = Decimal("0")
    prefix = f"{currency} " if currency else ""
    return f"{prefix}{amount:,.2f}"


def _currency(settings: dict) -> str:
    return (settings.get("currency_symbol") or settings.get("currency_code") or "").strip()


def pdf_response(content: bytes, filename: str) -> HttpResponse:
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", filename).strip("-") or "document.pdf"
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{safe_name}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _text(value, style) -> Paragraph:
    safe = html.escape(str(value or "")).replace("\n", "<br/>")
    return Paragraph(safe or "&nbsp;", style)


def _style(name: str, **overrides) -> ParagraphStyle:
    base = getSampleStyleSheet()["Normal"]
    return ParagraphStyle(name, parent=base, **overrides)


def _client_lines(client) -> list[str]:
    if client is None:
        return ["Client record not found."]
    lines = [client.company_name]
    if client.contact_person:
        lines.append(client.contact_person)
    if client.email:
        lines.append(client.email)
    if client.phone:
        lines.append(client.phone)
    if client.address:
        lines.extend([part for part in str(client.address).splitlines() if part])
    location = " · ".join(part for part in (client.city, client.country) if part)
    if location:
        lines.append(location)
    if client.tax_id:
        lines.append(f"PIN: {client.tax_id}")
    return lines


def _bank_lines(bank) -> list[str]:
    if bank is None:
        return []
    lines = [bank.bank_name]
    if bank.branch:
        lines.append(bank.branch)
    lines.append(f"Account: {bank.account_name}")
    lines.append(bank.account_number)
    if bank.swift_code:
        lines.append(f"SWIFT: {bank.swift_code}")
    if bank.currency:
        lines.append(bank.currency)
    return lines


def _render_document(
    *,
    title: str,
    number: str,
    status: str,
    issue_label: str,
    issue_date,
    second_label: str,
    second_date,
    client,
    items,
    totals: dict,
    notes: str,
    terms: str,
    bank,
    settings: dict,
    filename_label: str,
) -> bytes:
    buffer = io.BytesIO()
    company_name = settings.get("company_name") or ""
    currency = _currency(settings)
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=f"{title} {number}".strip(),
        author=company_name or "Velldot ERP",
        subject=title,
    )

    body = _style("Body", fontSize=8.5, leading=11, textColor=NAVY)
    small = _style("Small", fontSize=7.5, leading=9.5, textColor=SLATE)
    label = _style("Label", fontSize=7, leading=9, textColor=SLATE)
    strong = _style("Strong", fontSize=9, leading=11.5, textColor=NAVY, fontName="Helvetica-Bold")
    company_style = _style(
        "Company", fontSize=17, leading=20, textColor=NAVY, fontName="Helvetica-Bold"
    )
    doc_style = _style(
        "DocTitle", fontSize=22, leading=24, textColor=GOLD, fontName="Helvetica-Bold"
    )
    meta_style = _style("Meta", fontSize=8, leading=11, textColor=SLATE, alignment=2)
    section_style = _style(
        "Section", fontSize=10, leading=12, textColor=NAVY, fontName="Helvetica-Bold"
    )
    table_head = _style(
        "TableHead", fontSize=7.5, leading=9, textColor=colors.white, fontName="Helvetica-Bold"
    )
    table_cell = _style("TableCell", fontSize=8, leading=10.5, textColor=NAVY)
    table_cell_right = _style(
        "TableCellRight", fontSize=8, leading=10.5, textColor=NAVY, alignment=2
    )
    total_style = _style(
        "Total", fontSize=10, leading=12, textColor=NAVY, fontName="Helvetica-Bold", alignment=2
    )

    story: list = []

    company_block = [_text(company_name or "Velldot ERP", company_style)]
    company_details = [
        value
        for value in (
            settings.get("company_address"),
            settings.get("company_phone"),
            settings.get("company_email"),
            settings.get("company_website"),
            f"PIN: {settings.get('company_pin')}" if settings.get("company_pin") else "",
        )
        if value
    ]
    if company_details:
        company_block.append(Spacer(1, 3))
        company_block.append(_text(" · ".join(company_details), small))

    document_block = [
        _text(title, doc_style),
        Spacer(1, 4),
        _text(number, strong),
        _text(status, small),
        _text(f"{issue_label}: {issue_date:%d %b %Y}" if issue_date else "", small),
        _text(f"{second_label}: {second_date:%d %b %Y}" if second_date else "", meta_style),
    ]

    header = Table(
        [[company_block, document_block]],
        colWidths=[CONTENT_WIDTH * 0.58, CONTENT_WIDTH * 0.42],
    )
    header.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(header)
    story.append(Spacer(1, 6))
    story.append(
        Table(
            [[""]],
            colWidths=[CONTENT_WIDTH],
            rowHeights=[2],
            style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), GOLD)]),
        )
    )
    story.append(Spacer(1, 10))

    client_cell = [_text("BILL TO", label), Spacer(1, 2)]
    client_cell.extend(_text(line, body if index == 0 else small) for index, line in enumerate(_client_lines(client)))
    bank_lines = _bank_lines(bank)
    details_cell = [_text("PAYMENT DETAILS", label), Spacer(1, 2)]
    if bank_lines:
        details_cell.extend(_text(line, body if index == 0 else small) for index, line in enumerate(bank_lines))
    else:
        details_cell.append(_text("No bank account selected.", small))
    if terms:
        details_cell.append(Spacer(1, 4))
        details_cell.append(_text("Terms", label))
        details_cell.append(_text(terms, small))

    details = Table(
        [[client_cell, details_cell]],
        colWidths=[CONTENT_WIDTH * 0.55, CONTENT_WIDTH * 0.45],
    )
    details.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                ("BOX", (0, 0), (-1, -1), 0.5, LIGHT),
                ("LINEAFTER", (0, 0), (0, 0), 0.5, LIGHT),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(details)
    story.append(Spacer(1, 14))

    story.append(_text("ITEMS", section_style))
    story.append(Spacer(1, 5))

    rows = [
        [
            _text("#", table_head),
            _text("Description", table_head),
            _text("Qty", table_head),
            _text("Unit price", table_head),
            _text("Disc %", table_head),
            _text("Line total", table_head),
        ]
    ]
    item_list = list(items or [])
    for index, item in enumerate(item_list, start=1):
        rows.append(
            [
                _text(index, table_cell_right),
                _text(item.description, table_cell),
                _text(f"{Decimal(str(item.quantity or 0)):,.2f}", table_cell_right),
                _text(_money(item.unit_price, currency), table_cell_right),
                _text(f"{Decimal(str(item.discount or 0)):,.2f}", table_cell_right),
                _text(_money(item.total, currency), table_cell_right),
            ]
        )
    if not item_list:
        rows.append(
            [
                _text("", table_cell),
                _text("No line items.", table_cell),
                "",
                "",
                "",
                "",
            ]
        )

    items_table = Table(
        rows,
        colWidths=[10 * mm, 88 * mm, 17 * mm, 25 * mm, 15 * mm, 19 * mm],
        repeatRows=1,
    )
    item_style = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.35, LIGHT),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    for index in range(1, len(rows)):
        if index % 2 == 0:
            item_style.append(("BACKGROUND", (0, index), (-1, index), PAPER))
    items_table.setStyle(TableStyle(item_style))
    story.append(items_table)
    story.append(Spacer(1, 10))

    summary_rows = [
        ["Subtotal", _money(totals.get("subtotal"), currency)],
        ["Discount", f"- {_money(totals.get('discount'), currency)}"],
        ["Tax", _money(totals.get("tax"), currency)],
    ]
    if totals.get("paid") is not None:
        summary_rows.append(["Paid", f"- {_money(totals.get('paid'), currency)}"])
    if totals.get("balance") is not None:
        summary_rows.append(["Balance due", _money(totals.get("balance"), currency)])
    else:
        summary_rows.append(["Total", _money(totals.get("total"), currency)])

    summary_data = []
    for row_index, (summary_label, summary_value) in enumerate(summary_rows):
        is_total = row_index == len(summary_rows) - 1
        summary_data.append(
            [
                _text(summary_label, strong if is_total else table_cell),
                _text(summary_value, total_style if is_total else table_cell_right),
            ]
        )
    summary = Table(summary_data, colWidths=[42 * mm, 38 * mm], hAlign="RIGHT")
    summary.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                ("BOX", (0, 0), (-1, -1), 0.5, LIGHT),
                ("INNERGRID", (0, 0), (-1, -1), 0.35, LIGHT),
                ("BACKGROUND", (0, len(summary_data) - 1), (-1, len(summary_data) - 1), colors.HexColor("#fdf6dc")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(KeepTogether([summary]))
    story.append(Spacer(1, 12))

    if notes:
        story.append(_text("NOTES", section_style))
        story.append(Spacer(1, 3))
        story.append(_text(notes, body))
        story.append(Spacer(1, 8))
    if terms and not bank_lines:
        story.append(_text("TERMS", section_style))
        story.append(Spacer(1, 3))
        story.append(_text(terms, body))
        story.append(Spacer(1, 8))

    story.append(Spacer(1, 4))
    story.append(
        _text(
            f"{filename_label} {number} · Generated {timezone.localdate():%d %b %Y}",
            small,
        )
    )

    def draw_footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(LIGHT)
        canvas.setLineWidth(0.5)
        canvas.line(LEFT_MARGIN, 15 * mm, PAGE_WIDTH - RIGHT_MARGIN, 15 * mm)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(SLATE)
        if company_name:
            canvas.drawString(LEFT_MARGIN, 10 * mm, company_name)
        canvas.drawRightString(
            PAGE_WIDTH - RIGHT_MARGIN, 10 * mm, f"Page {canvas.getPageNumber()}"
        )
        canvas.restoreState()

    document.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return buffer.getvalue()


def quotation_pdf(quote, items, client, bank, settings: dict) -> bytes:
    return _render_document(
        title="QUOTATION",
        number=quote.quote_number,
        status=quote.get_status_display(),
        issue_label="Issued",
        issue_date=quote.issue_date,
        second_label="Valid until",
        second_date=quote.valid_until,
        client=client,
        items=items,
        totals={
            "subtotal": quote.subtotal,
            "discount": quote.discount_amount,
            "tax": quote.tax_amount,
            "total": quote.total_amount,
        },
        notes=quote.notes,
        terms=quote.terms_conditions or settings.get("quote_terms", ""),
        bank=bank,
        settings=settings,
        filename_label="Quotation",
    )


def invoice_pdf(invoice, items, client, bank, settings: dict) -> bytes:
    balance = (invoice.total_amount or Decimal("0")) - (invoice.paid_amount or Decimal("0"))
    return _render_document(
        title="INVOICE",
        number=invoice.invoice_number,
        status=invoice.get_status_display(),
        issue_label="Issued",
        issue_date=invoice.invoice_date,
        second_label="Due",
        second_date=invoice.due_date,
        client=client,
        items=items,
        totals={
            "subtotal": invoice.subtotal,
            "discount": invoice.discount_amount,
            "tax": invoice.tax_amount,
            "total": invoice.total_amount,
            "paid": invoice.paid_amount,
            "balance": balance,
        },
        notes=invoice.notes,
        terms=invoice.payment_terms or settings.get("invoice_terms", ""),
        bank=bank,
        settings=settings,
        filename_label="Invoice",
    )
