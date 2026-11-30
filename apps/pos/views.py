"""Point-of-sale terminal, sales history, receipts, refunds and till sessions."""

from __future__ import annotations

import base64
import csv
import io
import json
import uuid
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import F, Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.services import AccountingError
from apps.core.models import Client, EtimsSubmission, Product, ProductCategory, User
from apps.core.permissions import get_access, module_access_required
from apps.core.security import client_ip
from apps.core.ui import paginate
from apps.pos.forms import (
    OperatorPinForm,
    RefundForm,
    SessionCloseForm,
    SessionOpenForm,
    VoidSaleForm,
)
from apps.pos.models import (
    PosCashierPin,
    PosPayment,
    PosRefund,
    PosSale,
    PosSaleItem,
    PosSession,
    PosSessionOperator,
    PosShiftReport,
)
from apps.pos.services import (
    PosError,
    active_operator,
    clear_cashier_pin,
    close_session,
    create_refund,
    create_sale,
    lock_terminal,
    lookup_product,
    method_labels,
    money,
    open_session,
    operator_breakdown,
    operator_users,
    payment_methods,
    pos_policy,
    refundable_items,
    session_summary,
    set_cashier_pin,
    start_operator,
    submitted_etims_for_sale,
    touch_operator,
    void_sale,
)

ZERO = Decimal("0.00")
PAGE_SIZE = 15
SESSION_PAGE_SIZE = 20


def _user_names(ids):
    ids = {pk for pk in ids if pk}
    if not ids:
        return {}
    return {
        row.id: row.get_full_name() or row.email
        for row in User.objects.filter(id__in=ids)
    }


def _method_rows(*, enabled_only=False):
    return [
        {
            "code": row.code,
            "label": row.label,
            "is_cash": row.is_cash,
            "is_credit": row.is_credit,
            "requires_reference": row.requires_reference,
            "enabled": row.enabled,
        }
        for row in payment_methods(enabled_only=enabled_only)
    ]


def _decorate_sales(rows):
    rows = list(rows)
    names = _user_names(
        {row.cashier for row in rows}
        | {row.operator.user_id for row in rows if row.operator_id}
    )
    labels = method_labels()
    for sale in rows:
        sale.cashier_name = names.get(sale.cashier, f"User #{sale.cashier}")
        sale.operator_name = (
            names.get(sale.operator.user_id, sale.cashier_name)
            if sale.operator_id
            else sale.cashier_name
        )
        methods = []
        for payment in sale.payments.all():
            label = labels.get(payment.method, payment.method)
            if label not in methods:
                methods.append(label)
        sale.payment_label = " + ".join(methods) if methods else "Unpaid"
        sale.voidable = (
            sale.status == "completed"
            and sale.session.status == "open"
            and not sale.refunded_amount
            and not sale.invoice_id
        )
    return rows


def _request_meta(request):
    return client_ip(request), (request.META.get("HTTP_USER_AGENT") or "")[:500]


def _operator_json(row):
    if row is None:
        return None
    names = _user_names({row.user_id})
    return {
        "id": row.id,
        "user_id": row.user_id,
        "name": names.get(row.user_id, f"User #{row.user_id}"),
        "joined_at": row.joined_at.isoformat() if row.joined_at else None,
    }


def _today_stats():
    today = timezone.localdate()
    sales = PosSale.objects.filter(status="completed", created_at__date=today)
    revenue = sales.aggregate(total=Sum("total_amount"))["total"] or ZERO
    count = sales.count()
    items = (
        PosSaleItem.objects.filter(sale__status="completed", sale__created_at__date=today).aggregate(
            total=Sum("quantity")
        )["total"]
        or ZERO
    )
    refunds_today = PosRefund.objects.filter(created_at__date=today)
    refund_total = refunds_today.aggregate(total=Sum("total_amount"))["total"] or ZERO
    mix = (
        PosPayment.objects.filter(sale__status="completed", sale__created_at__date=today)
        .values("method")
        .annotate(total=Sum("amount"))
    )
    mix_map = {row["method"]: row["total"] for row in mix}
    change_total = sales.aggregate(total=Sum("change_amount"))["total"] or ZERO
    for tender in payment_methods(enabled_only=False):
        if tender.is_cash and change_total:
            mix_map[tender.code] = mix_map.get(tender.code, ZERO) - change_total
    refund_mix = (
        PosRefund.objects.filter(created_at__date=today)
        .values("method")
        .annotate(total=Sum("total_amount"))
    )
    for row in refund_mix:
        mix_map[row["method"]] = mix_map.get(row["method"], ZERO) - row["total"]
    method_rows = []
    seen = set()
    for row in payment_methods(enabled_only=False):
        seen.add(row.code)
        method_rows.append(
            {
                "code": row.code,
                "label": row.label,
                "amount": money(mix_map.get(row.code, ZERO)),
                "zero": row.code not in mix_map,
            }
        )
    for code, amount in mix_map.items():
        if code not in seen:
            method_rows.append(
                {"code": code, "label": code, "amount": money(amount), "zero": False}
            )
    open_sessions = list(PosSession.objects.filter(status="open"))
    expected_cash = sum((session_summary(row)["expected_cash"] for row in open_sessions), ZERO)
    return {
        "sales": count,
        "revenue": money(revenue),
        "refunds": money(refund_total),
        "net_revenue": money(revenue - refund_total),
        "refund_count": refunds_today.count(),
        "items": items,
        "average": money(revenue / count) if count else ZERO,
        "payment_rows": method_rows,
        "open_sessions": len(open_sessions),
        "expected_cash": money(expected_cash),
    }


def _open_session_for(user):
    return (
        PosSession.objects.filter(status="open", opened_by=user.id)
        .order_by("-opened_at", "-id")
        .first()
    )


def _qr_data_uri(value: str) -> str:
    if not value:
        return ""
    try:
        import segno

        buffer = io.BytesIO()
        segno.make(value, error="m").save(buffer, kind="png", scale=4, border=2)
        return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    except Exception:
        return ""


def _parse_decimal(value):
    try:
        return Decimal(str(value).replace(",", "").strip() or "0")
    except (InvalidOperation, TypeError, ValueError):
        return ZERO


# ---------------------------------------------------------------------------
# Terminal
# ---------------------------------------------------------------------------
@login_required
@module_access_required("pos")
def terminal(request):
    access = get_access(request.user)
    open_session = _open_session_for(request.user)
    category_names = {
        row.id: row.category_name for row in ProductCategory.objects.all()
    }
    products = list(Product.objects.filter(status="active").order_by("name"))
    used_categories = set()
    for product in products:
        product.category_name = category_names.get(product.category_id, "Uncategorised")
        used_categories.add(product.category_id)
        if product.type == "service":
            product.stock_state = "service"
            product.display_stock = "Service"
        else:
            stock = product.current_stock or ZERO
            product.display_stock = f"{stock:.2f} {product.unit or 'units'}"
            if stock <= 0:
                product.stock_state = "out"
            elif product.reorder_level and stock <= product.reorder_level:
                product.stock_state = "low"
            else:
                product.stock_state = "ok"
    categories = sorted(
        ({"id": key, "name": category_names.get(key, "Uncategorised")} for key in used_categories),
        key=lambda row: row["name"],
    )
    policy = pos_policy()
    active = touch_operator(open_session) if open_session is not None else None
    operator_rows = operator_users() if open_session is not None else []

    context = {
        "page_title": "POS Terminal - Velldot ERP",
        "open_session": open_session,
        "active_operator": active,
        "terminal_locked": bool(open_session is not None and active is None),
        "operator_users": operator_rows,
        "operator_users_json": json.dumps(operator_rows).replace("<", "\\u003c"),
        "products": products,
        "categories": categories,
        "clients": Client.objects.filter(status="active").order_by("company_name")[:200],
        "open_form": SessionOpenForm(),
        "can_sell": access.can("pos", "create"),
        "can_void": access.can("pos", "delete"),
        "can_manage_operators": access.can("pos", "edit"),
        "today": _today_stats(),
        "recent_sales": [],
        "payment_methods_json": json.dumps(_method_rows(enabled_only=True)).replace("<", "\\u003c"),
        "pos_policy": policy,
    }
    if open_session is not None:
        names = _user_names({active.user_id} if active else set())
        context["active_operator_name"] = (
            names.get(active.user_id, f"User #{active.user_id}") if active else ""
        )
        context["session_stats"] = session_summary(open_session)
        context["recent_sales"] = _decorate_sales(
            PosSale.objects.filter(session=open_session)
            .select_related("session", "operator")
            .prefetch_related("payments", "items")
            .order_by("-created_at", "-id")[:5]
        )
        context["open_form"] = None
    return render(request, "pos/terminal.html", context)


@login_required
@module_access_required("pos")
def checkout(request):
    if request.method != "POST":
        return redirect("/pos/")
    access = get_access(request.user)
    if not access.can("pos", "create"):
        return JsonResponse({"ok": False, "error": "You do not have permission to sell."}, status=403)
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "error": "The checkout request was malformed."}, status=400)

    session_id = payload.get("session_id")
    if session_id:
        session = PosSession.objects.filter(
            pk=session_id, opened_by=request.user.id
        ).first()
    else:
        session = _open_session_for(request.user)
    if session is None:
        return JsonResponse(
            {"ok": False, "error": "Open a till session before taking a sale."}, status=400
        )

    client = None
    client_id = payload.get("client_id")
    if client_id:
        client = Client.objects.filter(pk=client_id, status="active").first()
        if client is None:
            return JsonResponse({"ok": False, "error": "That customer could not be found."}, status=400)

    ip_address, user_agent = _request_meta(request)
    try:
        sale = create_sale(
            session=session,
            cashier_id=request.user.id,
            items=payload.get("items") or [],
            payments=payload.get("payments") or [],
            discount=payload.get("discount") or ZERO,
            client=client,
            customer_name=payload.get("customer_name") or "",
            customer_phone=payload.get("customer_phone") or "",
            notes=payload.get("notes") or "",
            client_reference=payload.get("client_reference") or "",
            operator_user_id=payload.get("operator_user_id") or None,
            pin=payload.get("pin") or None,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    except (PosError, AccountingError) as error:
        return JsonResponse({"ok": False, "error": str(error)}, status=400)

    return JsonResponse(
        {
            "ok": True,
            "sale_id": sale.id,
            "sale_number": sale.sale_number,
            "total": str(sale.total_amount),
            "change": str(sale.change_amount),
            "invoice_id": sale.invoice_id,
            "operator_id": sale.operator_id,
            "cashier": sale.cashier,
            "redirect": f"/pos/sales/{sale.id}",
        }
    )


# ---------------------------------------------------------------------------
# Sales and receipts
# ---------------------------------------------------------------------------
@login_required
@module_access_required("pos")
def sales(request):
    access = get_access(request.user)
    queryset = (
        PosSale.objects.select_related("session", "operator")
        .prefetch_related("items", "payments")
        .order_by("-created_at", "-id")
    )
    query = (request.GET.get("q") or "").strip()
    status = request.GET.get("status") or ""
    method = request.GET.get("method") or ""
    date_from = request.GET.get("from") or ""
    date_to = request.GET.get("to") or ""
    session_id = request.GET.get("session") or ""
    if query:
        queryset = queryset.filter(
            Q(sale_number__icontains=query)
            | Q(customer_name__icontains=query)
            | Q(customer_phone__icontains=query)
        )
    if status:
        queryset = queryset.filter(status=status)
    if method:
        queryset = queryset.filter(payments__method=method).distinct()
    if session_id:
        queryset = queryset.filter(session_id=session_id)
    parsed_from = _parse_day(date_from)
    parsed_to = _parse_day(date_to)
    if parsed_from:
        queryset = queryset.filter(created_at__date__gte=parsed_from)
    if parsed_to:
        queryset = queryset.filter(created_at__date__lte=parsed_to)

    page_obj = paginate(request, queryset, PAGE_SIZE)
    rows = _decorate_sales(page_obj.object_list)
    return render(
        request,
        "pos/sales.html",
        {
            "page_title": "POS Sales - Velldot ERP",
            "page_obj": page_obj,
            "sales": rows,
            "today": _today_stats(),
            "filters": {
                "q": query,
                "status": status,
                "method": method,
                "from": date_from,
                "to": date_to,
                "session": session_id,
            },
            "payment_methods": [(row["code"], row["label"]) for row in _method_rows()],
            "can_void": access.can("pos", "delete"),
        },
    )


def _parse_day(value):
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


@login_required
@module_access_required("pos")
def receipt(request, sale_id):
    access = get_access(request.user)
    sale = get_object_or_404(
        PosSale.objects.select_related("session", "client", "operator"), pk=sale_id
    )
    items = list(sale.items.select_related("product"))
    payments = list(sale.payments.all())
    names = _user_names(
        {sale.cashier} | ({sale.operator.user_id} if sale.operator_id else set())
    )
    cashier_name = names.get(sale.cashier, f"User #{sale.cashier}")
    operator_name = (
        names.get(sale.operator.user_id, cashier_name)
        if sale.operator_id
        else cashier_name
    )
    unlocked = sale.session.status == "open" and active_operator(sale.session) is not None
    submission = (
        EtimsSubmission.objects.filter(pos_sale=sale).order_by("-id").first()
    )
    refunds = list(
        sale.refunds.prefetch_related("items").order_by("-created_at", "-id")
    )
    remaining = refundable_items(sale)
    has_remaining = any(row["refundable"] for row in remaining)
    filed = submission is not None and submission.status == "submitted"
    can_void = (
        access.can("pos", "delete")
        and sale.status == "completed"
        and unlocked
        and not refunds
        and not sale.invoice_id
        and not filed
    )
    can_refund = (
        access.can("pos", "edit")
        and sale.status == "completed"
        and unlocked
        and not sale.invoice_id
        and has_remaining
    )
    return render(
        request,
        "pos/receipt.html",
        {
            "page_title": f"Receipt {sale.sale_number} - Velldot ERP",
            "sale": sale,
            "items": items,
            "payments": payments,
            "cashier_name": cashier_name,
            "operator_name": operator_name,
            "can_void": can_void,
            "void_form": VoidSaleForm(),
            "method_labels": method_labels(),
            "submission": submission,
            "kra_qr": _qr_data_uri(submission.kra_qr_url) if filed else "",
            "refunds": refunds,
            "can_refund": can_refund,
            "refund_session": _open_session_for(request.user),
            "receipt_footer": pos_policy()["receipt_footer"],
        },
    )


@login_required
@module_access_required("pos")
def sale_void(request, sale_id):
    access = get_access(request.user)
    sale = get_object_or_404(PosSale.objects.select_related("session"), pk=sale_id)
    if not access.can("pos", "delete"):
        messages.error(request, "You do not have permission to void sales.")
        return redirect(f"/pos/sales/{sale.id}")
    if request.method != "POST":
        return redirect(f"/pos/sales/{sale.id}")
    form = VoidSaleForm(request.POST)
    reason = form.cleaned_data["reason"] if form.is_valid() else ""
    if sale.session.status == "open" and active_operator(sale.session) is None:
        messages.error(request, "Unlock the terminal with a POS PIN before voiding sales.")
        return redirect(f"/pos/sales/{sale.id}")
    ip_address, user_agent = _request_meta(request)
    try:
        void_sale(
            sale,
            request.user.id,
            reason,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    except (PosError, AccountingError) as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"Sale {sale.sale_number} voided and stock restored.")
    return redirect(f"/pos/sales/{sale.id}")


# ---------------------------------------------------------------------------
# Refunds
# ---------------------------------------------------------------------------
@login_required
@module_access_required("pos")
def sale_refund(request, sale_id):
    access = get_access(request.user)
    sale = get_object_or_404(
        PosSale.objects.select_related("session", "client"), pk=sale_id
    )
    if not access.can("pos", "edit"):
        messages.error(request, "You do not have permission to process refunds.")
        return redirect(f"/pos/sales/{sale.id}")
    if sale.invoice_id:
        messages.error(
            request,
            "This sale was invoiced on account. Issue a credit note from the invoice instead.",
        )
        return redirect(f"/pos/sales/{sale.id}")
    methods = [
        row for row in _method_rows(enabled_only=True) if not row["is_credit"]
    ]
    session = _open_session_for(request.user)
    active = touch_operator(session) if session is not None else None
    if session is not None and active is None:
        messages.error(
            request, "Unlock the terminal with a POS PIN before processing refunds."
        )
        return redirect(f"/pos/sales/{sale.id}")
    rows = [row for row in refundable_items(sale) if row["refundable"]]
    if not rows and request.method != "POST":
        messages.info(request, "There is nothing left to refund on this sale.")
        return redirect(f"/pos/sales/{sale.id}")

    if request.method == "POST":
        refund_idempotency_key = (request.POST.get("idempotency_key") or "").strip()
        form = RefundForm(request.POST, methods=methods)
        if not refund_idempotency_key:
            messages.error(request, "Reload the refund form and try again.")
        elif not form.is_valid():
            messages.error(request, "Choose a refund method and record the reason.")
        elif session is None:
            messages.error(request, "Open a till session before processing a refund.")
        else:
            items = []
            for item in sale.items.order_by("pk"):
                quantity = _parse_decimal(request.POST.get(f"qty_{item.id}"))
                if quantity <= ZERO:
                    continue
                items.append(
                    {
                        "sale_item_id": item.id,
                        "quantity": quantity,
                        "restock": bool(request.POST.get(f"restock_{item.id}")),
                    }
                )
            ip_address, user_agent = _request_meta(request)
            try:
                refund = create_refund(
                    sale=sale,
                    session=session,
                    items=items,
                    method=form.cleaned_data["method"],
                    reference=form.cleaned_data.get("reference") or "",
                    reason=form.cleaned_data["reason"],
                    user_id=active.user_id,
                    operator=active,
                    idempotency_key=refund_idempotency_key,
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
            except (PosError, AccountingError) as error:
                messages.error(request, str(error))
            else:
                messages.success(
                    request,
                    f"Refund {refund.refund_number} recorded for {refund.total_amount:.2f}.",
                )
                return redirect(f"/pos/refunds/{refund.id}")
    else:
        refund_idempotency_key = str(uuid.uuid4())
        form = RefundForm(methods=methods)

    return render(
        request,
        "pos/refund.html",
        {
            "page_title": f"Refund {sale.sale_number} - Velldot ERP",
            "sale": sale,
            "rows": rows,
            "form": form,
            "session": session,
            "policy": pos_policy(),
            "refund_idempotency_key": refund_idempotency_key,
        },
    )


@login_required
@module_access_required("pos")
def refund_receipt(request, refund_id):
    refund = get_object_or_404(
        PosRefund.objects.select_related("sale", "session", "operator"), pk=refund_id
    )
    names = _user_names(
        {refund.refunded_by}
        | ({refund.operator.user_id} if refund.operator_id else set())
    )
    user_name = names.get(refund.refunded_by, f"User #{refund.refunded_by}")
    operator_name = (
        names.get(refund.operator.user_id, user_name)
        if refund.operator_id
        else user_name
    )
    submission = (
        EtimsSubmission.objects.filter(pos_refund=refund).order_by("-id").first()
    )
    return render(
        request,
        "pos/refund_receipt.html",
        {
            "page_title": f"Refund {refund.refund_number} - Velldot ERP",
            "refund": refund,
            "items": list(refund.items.select_related("sale_item__product")),
            "user_name": user_name,
            "operator_name": operator_name,
            "method_labels": method_labels(),
            "submission": submission,
            "kra_qr": _qr_data_uri(submission.kra_qr_url) if submission else "",
            "receipt_footer": pos_policy()["receipt_footer"],
        },
    )


# ---------------------------------------------------------------------------
# Sessions and cash-up
# ---------------------------------------------------------------------------
def _decorate_sessions(rows):
    rows = list(rows)
    active_rows = {
        row.session_id: row.user_id
        for row in PosSessionOperator.objects.filter(
            session_id__in=[session.id for session in rows], left_at__isnull=True
        )
    }
    names = _user_names(
        {row.opened_by for row in rows}
        | {row.closed_by for row in rows}
        | set(active_rows.values())
    )
    for session in rows:
        summary = session_summary(session)
        session.summary = summary
        session.opener_name = names.get(session.opened_by, f"User #{session.opened_by}")
        session.closer_name = names.get(session.closed_by, "") if session.closed_by else ""
        session.active_operator_name = names.get(active_rows.get(session.id), "")
    return rows


@login_required
@module_access_required("pos")
def session_list(request):
    access = get_access(request.user)
    rows = _decorate_sessions(
        PosSession.objects.order_by("-opened_at", "-id")[:SESSION_PAGE_SIZE]
    )
    open_rows = [row for row in rows if row.status == "open"]
    return render(
        request,
        "pos/sessions.html",
        {
            "page_title": "Till Sessions - Velldot ERP",
            "sessions": rows,
            "open_sessions": open_rows,
            "open_form": SessionOpenForm(),
            "today": _today_stats(),
            "can_open": access.can("pos", "create"),
            "can_close": access.can("pos", "edit"),
            "can_manage_operators": access.can("pos", "edit"),
        },
    )


@login_required
@module_access_required("pos")
def session_open(request):
    access = get_access(request.user)
    if not access.can("pos", "create"):
        messages.error(request, "You do not have permission to open a till.")
        return redirect("/pos/sessions")
    if request.method != "POST":
        return redirect("/pos/sessions")
    form = SessionOpenForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Please correct the till details.")
        return redirect("/pos/sessions")
    ip_address, user_agent = _request_meta(request)
    try:
        session = open_session(
            terminal_name=form.cleaned_data["terminal_name"],
            opening_float=form.cleaned_data["opening_float"] or ZERO,
            notes=form.cleaned_data.get("notes") or "",
            user_id=request.user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    except PosError as error:
        messages.error(request, str(error))
        return redirect("/pos/sessions")
    messages.success(
        request, f"Till {session.session_number} opened on {session.terminal_name}."
    )
    target = request.POST.get("next") or "/pos/"
    if not target.startswith("/pos"):
        target = "/pos/"
    return redirect(target)


@login_required
@module_access_required("pos")
def session_detail(request, session_id):
    access = get_access(request.user)
    session = get_object_or_404(PosSession, pk=session_id)
    summary = session_summary(session)
    active = active_operator(session)
    names = _user_names(
        {session.opened_by, session.closed_by}
        | ({active.user_id} if active else set())
    )
    session.opener_name = names.get(session.opened_by, f"User #{session.opened_by}")
    session.closer_name = names.get(session.closed_by, "") if session.closed_by else ""
    active_operator_name = names.get(active.user_id, f"User #{active.user_id}") if active else ""
    rows = _decorate_sales(
        PosSale.objects.filter(session=session)
        .select_related("session", "operator")
        .prefetch_related("items", "payments")
        .order_by("-created_at", "-id")
    )
    labels = method_labels()
    method_rows = [
        {"code": code, "label": labels.get(code, code), "amount": amount}
        for code, amount in summary["by_method"].items()
    ]
    refunds = list(
        PosRefund.objects.filter(session=session)
        .select_related("sale")
        .prefetch_related("items")
        .order_by("-created_at", "-id")
    )
    close_form = SessionCloseForm(
        initial={"closing_float": summary["expected_cash"]}
    ) if session.status == "open" else None
    return render(
        request,
        "pos/session_detail.html",
        {
            "page_title": f"Till {session.session_number} - Velldot ERP",
            "session": session,
            "summary": summary,
            "method_rows": method_rows,
            "sales": rows,
            "refunds": refunds,
            "operators": operator_breakdown(session),
            "active_operator": active,
            "active_operator_name": active_operator_name,
            "shift_report": PosShiftReport.objects.filter(session=session).first(),
            "close_form": close_form,
            "can_close": access.can("pos", "edit") and session.status == "open",
            "can_void": access.can("pos", "delete"),
            "can_manage_operators": access.can("pos", "edit"),
        },
    )


@login_required
@module_access_required("pos")
def session_close(request, session_id):
    access = get_access(request.user)
    session = get_object_or_404(PosSession, pk=session_id)
    if not access.can("pos", "edit"):
        messages.error(request, "You do not have permission to close tills.")
        return redirect(f"/pos/sessions/{session.id}")
    if request.method != "POST":
        return redirect(f"/pos/sessions/{session.id}")
    if session.status == "closed":
        messages.error(request, "This session is already closed.")
        return redirect(f"/pos/sessions/{session.id}")
    form = SessionCloseForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter the counted cash amount.")
        return redirect(f"/pos/sessions/{session.id}")
    ip_address, user_agent = _request_meta(request)
    try:
        report = close_session(
            session,
            user_id=request.user.id,
            counted_cash=form.cleaned_data["closing_float"] or ZERO,
            notes=form.cleaned_data.get("notes") or "",
            ip_address=ip_address,
            user_agent=user_agent,
        )
    except PosError as error:
        messages.error(request, str(error))
        return redirect(f"/pos/sessions/{session.id}")
    messages.success(
        request,
        f"Till {session.session_number} closed with a variance of {report.variance:.2f}. "
        "The shift balancing report is ready.",
    )
    return redirect(f"/pos/sessions/{session.id}/report")


@login_required
@module_access_required("pos")
def session_report(request, session_id):
    session = get_object_or_404(PosSession, pk=session_id)
    report = PosShiftReport.objects.filter(session=session).first()
    summary = session_summary(session)
    names = _user_names({session.opened_by, session.closed_by})
    session.opener_name = names.get(session.opened_by, f"User #{session.opened_by}")
    session.closer_name = names.get(session.closed_by, "") if session.closed_by else ""
    labels = method_labels()
    method_rows = [
        {"code": code, "label": labels.get(code, code), "amount": amount}
        for code, amount in summary["by_method"].items()
    ]
    return render(
        request,
        "pos/shift_report.html",
        {
            "page_title": f"Shift Report {session.session_number} - Velldot ERP",
            "session": session,
            "report": report,
            "summary": summary,
            "method_rows": method_rows,
            "operators": operator_breakdown(session),
            "expected_cash": report.expected_cash if report else summary["expected_cash"],
            "counted_cash": report.counted_cash if report else None,
            "variance": report.variance if report else None,
            "closed": session.status == "closed",
        },
    )


@login_required
@module_access_required("pos")
def session_report_csv(request, session_id):
    session = get_object_or_404(PosSession, pk=session_id)
    report = PosShiftReport.objects.filter(session=session).first()
    summary = session_summary(session)
    operators = operator_breakdown(session)
    labels = method_labels()
    names = _user_names({session.opened_by, session.closed_by})
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = (
        f'attachment; filename="shift-{session.session_number}.csv"'
    )
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(["Velldot ERP shift balancing report"])
    writer.writerow(["Session", session.session_number])
    writer.writerow(["Terminal", session.terminal_name])
    writer.writerow(["Status", session.get_status_display()])
    writer.writerow(["Opened by", names.get(session.opened_by, f"User #{session.opened_by}")])
    writer.writerow(["Opened at", timezone.localtime(session.opened_at).strftime("%Y-%m-%d %H:%M")])
    if session.closed_at:
        writer.writerow(
            [
                "Closed by",
                names.get(session.closed_by, f"User #{session.closed_by}")
                if session.closed_by
                else "",
            ]
        )
        writer.writerow(
            [
                "Closed at",
                timezone.localtime(session.closed_at).strftime("%Y-%m-%d %H:%M"),
            ]
        )
    writer.writerow(["Opening float", session.opening_float])
    writer.writerow(
        [
            "Expected cash",
            report.expected_cash if report else summary["expected_cash"],
        ]
    )
    if report:
        writer.writerow(["Counted cash", report.counted_cash])
        writer.writerow(["Variance", report.variance])
    writer.writerow([])
    writer.writerow(["Sales summary", "Value"])
    writer.writerow(["Completed sales", summary["count"]])
    writer.writerow(["Gross sales", summary["gross"]])
    writer.writerow(["Refunds", summary["refunds"]])
    writer.writerow(["Net sales", summary["net"]])
    writer.writerow(["Discounts", summary["discounts"]])
    writer.writerow(["Tax", summary["tax"]])
    writer.writerow(["Change given", summary["change"]])
    writer.writerow([])
    writer.writerow(["Payment method", "Net amount"])
    for code, amount in summary["by_method"].items():
        writer.writerow([labels.get(code, code), amount])
    writer.writerow([])
    writer.writerow(["Cashier", "Sales", "Sales total", "Refunds", "Refund total", "Net"])
    for row in operators:
        writer.writerow(
            [
                row["name"],
                row["sales_count"],
                row["sales_total"],
                row["refunds_count"],
                row["refunds_total"],
                row["net"],
            ]
        )
    writer.writerow([])
    writer.writerow(["Sale", "Time", "Cashier", "Status", "Items", "Total"])
    for sale in (
        PosSale.objects.filter(session=session)
        .select_related("operator")
        .prefetch_related("items")
        .order_by("created_at", "id")
    ):
        writer.writerow(
            [
                sale.sale_number,
                timezone.localtime(sale.created_at).strftime("%Y-%m-%d %H:%M"),
                sale.operator.user_id if sale.operator_id else sale.cashier,
                sale.get_status_display(),
                sum((item.quantity for item in sale.items.all()), ZERO),
                sale.total_amount,
            ]
        )
    return response


# ---------------------------------------------------------------------------
# Scanner and operator APIs
# ---------------------------------------------------------------------------
@login_required
@module_access_required("pos")
def api_lookup(request):
    if request.method != "GET":
        return JsonResponse({"ok": False, "error": "Use GET for lookups."}, status=405)
    product = lookup_product(request.GET.get("code") or "")
    if product is None:
        return JsonResponse(
            {
                "ok": False,
                "found": False,
                "error": "No active product matches that barcode or SKU.",
            },
            status=404,
        )
    return JsonResponse({"ok": True, "found": True, "product": product})


def _api_session(request, payload):
    session_id = payload.get("session_id")
    if session_id:
        try:
            session = PosSession.objects.filter(pk=int(session_id), status="open").first()
        except (TypeError, ValueError):
            session = None
        if session is not None:
            return session
    return _open_session_for(request.user)


@login_required
@module_access_required("pos")
def api_operator(request):
    if request.method != "POST":
        return JsonResponse(
            {"ok": False, "error": "Use POST for operator actions."}, status=405
        )
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"ok": False, "error": "The operator request was malformed."}, status=400
        )
    session = _api_session(request, payload)
    if session is None:
        return JsonResponse(
            {"ok": False, "error": "Open a till session first."}, status=400
        )
    action = (payload.get("action") or "status").strip().lower()
    ip_address, user_agent = _request_meta(request)
    try:
        if action in {"status", "heartbeat"}:
            row = touch_operator(session)
            return JsonResponse(
                {
                    "ok": True,
                    "locked": row is None,
                    "operator": _operator_json(row),
                    "idle_minutes": pos_policy()["operator_idle_minutes"],
                }
            )
        if action == "switch":
            try:
                user_id = int(payload.get("user_id") or 0)
            except (TypeError, ValueError):
                raise PosError("Choose a cashier with a POS PIN.")
            row = start_operator(
                session,
                user_id=user_id,
                pin=payload.get("pin") or "",
                actor_id=request.user.id,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            return JsonResponse(
                {"ok": True, "locked": False, "operator": _operator_json(row)}
            )
        if action == "lock":
            row = lock_terminal(
                session,
                actor_id=request.user.id,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            return JsonResponse(
                {
                    "ok": True,
                    "locked": True,
                    "operator": None,
                    "locked_user_id": row.user_id if row else None,
                }
            )
        raise PosError("Unknown operator action.")
    except PosError as error:
        return JsonResponse(
            {
                "ok": False,
                "error": str(error),
                "locked": active_operator(session) is None,
            },
            status=400,
        )


@login_required
@module_access_required("pos")
def operator_settings(request):
    access = get_access(request.user)
    if not access.can("pos", "edit"):
        messages.error(request, "You do not have permission to manage POS operators.")
        return redirect("/pos/")
    users = list(
        User.objects.filter(status="active").order_by(
            "first_name", "last_name", "email"
        )
    )
    pins = {row.user_id: row for row in PosCashierPin.objects.all()}
    choices = [
        (user.id, f"{(user.get_full_name() or user.email)} · {user.email}")
        for user in users
    ]
    form = OperatorPinForm(choices=choices)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "pin":
            form = OperatorPinForm(request.POST, choices=choices)
            if form.is_valid():
                try:
                    set_cashier_pin(
                        user_id=int(form.cleaned_data["user_id"]),
                        pin=form.cleaned_data["pin"],
                        actor_id=request.user.id,
                    )
                except PosError as error:
                    messages.error(request, str(error))
                else:
                    messages.success(request, "POS PIN saved.")
                    return redirect("/pos/operators")
            else:
                messages.error(request, "Please correct the PIN fields.")
        elif action == "clear":
            try:
                user_id = int(request.POST.get("user_id") or 0)
            except (TypeError, ValueError):
                user_id = 0
            clear_cashier_pin(user_id=user_id, actor_id=request.user.id)
            messages.success(request, "POS PIN cleared.")
            return redirect("/pos/operators")
    rows = [
        {
            "user": user,
            "pin": pins.get(user.id),
            "can_sell": get_access(user).can("pos", "create"),
        }
        for user in users
    ]
    return render(
        request,
        "pos/operators.html",
        {
            "page_title": "POS Cashiers - Velldot ERP",
            "rows": rows,
            "form": form,
            "can_sell_operators": operator_users(),
            "active_count": len([row for row in rows if row["pin"]]),
        },
    )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@login_required
@module_access_required("pos")
def dashboard(request):
    today = timezone.localdate()
    stats = _today_stats()
    month_start = today.replace(day=1)
    top_products = list(
        PosSaleItem.objects.filter(
            sale__status="completed", sale__created_at__date__gte=month_start
        )
        .values("description")
        .annotate(quantity=Sum("quantity"), revenue=Sum("line_total"))
        .order_by("-revenue")[:6]
    )
    low_stock = list(
        Product.objects.filter(
            status="active", type="product", current_stock__lte=F("reorder_level")
        ).order_by("current_stock")[:6]
    )
    open_rows = _decorate_sessions(PosSession.objects.filter(status="open")[:5])
    recent_sales = _decorate_sales(
        PosSale.objects.select_related("session", "operator")
        .prefetch_related("items", "payments")
        .order_by("-created_at", "-id")[:8]
    )

    trend = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        day_sales = PosSale.objects.filter(status="completed", created_at__date=day)
        day_refunds = PosRefund.objects.filter(created_at__date=day)
        gross = day_sales.aggregate(total=Sum("total_amount"))["total"] or ZERO
        refunded = day_refunds.aggregate(total=Sum("total_amount"))["total"] or ZERO
        trend.append(
            {
                "date": day,
                "label": day.strftime("%a"),
                "revenue": money(gross - refunded),
                "gross": money(gross),
                "refunds": money(refunded),
                "count": day_sales.count(),
            }
        )
    peak = max((row["revenue"] for row in trend), default=ZERO) or Decimal("1")
    for row in trend:
        row["percent"] = round(float(row["revenue"] / peak * 100), 1)

    return render(
        request,
        "pos/dashboard.html",
        {
            "page_title": "POS Dashboard - Velldot ERP",
            "today": stats,
            "top_products": top_products,
            "low_stock": low_stock,
            "open_sessions": open_rows,
            "recent_sales": recent_sales,
            "trend": trend,
            "method_rows": stats["payment_rows"],
        },
    )
