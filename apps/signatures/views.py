"""Workspace screens for signatures, campaigns, cards, wallets and mailboxes."""

from __future__ import annotations

import secrets
from io import StringIO
from urllib.parse import urlencode

import segno
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.management import call_command
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.template import Context, Template
from django.template.exceptions import TemplateSyntaxError
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.models import Employee, User
from apps.core.permissions import get_access, module_access_required, permission_required
from apps.core.services import get_company_settings
from apps.core.ui import csv_response, paginate
from apps.signatures import providers
from apps.signatures.forms import (
    AppleWalletForm,
    BulkAssignForm,
    EmployeeSignatureForm,
    GoogleWalletForm,
    IntegrationForm,
    PublicCardSettingsForm,
    SignatureBannerForm,
    SignatureTemplateForm,
    WalletDesignForm,
)
from apps.signatures.models import (
    EmployeeSignature,
    PublicCardEvent,
    SignatureBanner,
    SignatureDeployment,
    SignatureIntegration,
    SignatureSyncTask,
    SignatureTemplate,
    WalletDesign,
    WalletPass,
)
from apps.signatures.sanitize import sanitize_signature_html
from apps.signatures.services import (
    SignatureError,
    absolute_url,
    build_vcard,
    deploy_assignment,
    disable_assignment,
    ensure_starter_content,
    mark_manual_deployment,
    public_base_url,
    qr_url,
    queue_banner_change,
    queue_sync,
    queue_template_change,
    record_audit,
    refresh_wallet_passes,
    render_signature,
    reveal_token,
    signature_context,
)
from apps.signatures.wallet import (
    WalletError,
    ensure_wallet_pass,
    wallet_status,
)

PAGE_SIZE = 20
PROVIDERS = {"microsoft": "Microsoft 365", "google": "Google Workspace"}


def _context(request, section: str, **extra) -> dict:
    access = get_access(request.user)
    submodules = (
        "dashboard",
        "employees",
        "templates",
        "banners",
        "deployments",
        "integrations",
        "wallet",
        "settings",
    )
    context = {
        "signature_section": section,
        "can_manage": access.can("signatures", "edit"),
        "can_configure": access.can("signatures", "manage"),
        "sig_access": {
            name: access.can("signatures", "view", submodule=name) for name in submodules
        },
        "sig_edit": {
            name: access.can("signatures", "edit", submodule=name) for name in submodules
        },
        "sig_manage": {
            name: access.can("signatures", "manage", submodule=name) for name in submodules
        },
    }
    context.update(extra)
    return context


def _sample_assignment(template: SignatureTemplate | None = None) -> EmployeeSignature:
    employee = Employee(
        employee_code="SAMPLE",
        first_name="Amina",
        last_name="Otieno",
        email="amina.otieno@example.com",
        job_title="Head of Operations",
        phone="+254 700 000 000",
        status="active",
        employment_status="active",
    )
    return EmployeeSignature(
        employee=employee,
        template=template,
        display_name="Amina Otieno",
        job_title="Head of Operations",
        email="amina.otieno@example.com",
        phone="+254 700 000 000",
        website="https://example.com",
        calendar_url="https://cal.com/example",
        pronouns="she/her",
        tagline="Operations that scale with care.",
        card_headline="Let's build something dependable.",
        public_enabled=True,
        signature_status="active",
    )


def _template_preview(template: SignatureTemplate, request) -> tuple[str, str]:
    """Render a draft template against sample data for the editor."""

    assignment = _sample_assignment(template)
    banner = template.default_banner if template.default_banner_id else None
    if banner is not None and not banner.live():
        banner = None
    context = signature_context(
        assignment, template, base=public_base_url(request), banner=banner
    )
    try:
        source = Template(template.html_template).render(Context(context, autoescape=True))
        text = Template(template.text_template or "").render(Context(context, autoescape=False))
    except TemplateSyntaxError as exc:
        return "", str(exc)
    return sanitize_signature_html(source), text


def _qr_data_uri(assignment: EmployeeSignature, request) -> str:
    try:
        url = qr_url(assignment, public_base_url(request))
        return segno.make(url, error="m").svg_data_uri(scale=4, border=2)
    except Exception:
        return ""


def _wallet_links(assignment: EmployeeSignature) -> dict:
    status = wallet_status()
    links = {}
    if not assignment.card_is_live:
        return links
    for platform in ("apple", "google"):
        if not status.get(platform):
            continue
        try:
            pass_record = ensure_wallet_pass(assignment, platform)
            token = reveal_token(assignment, f"wallet:{platform}")
            links[platform] = f"/wallet/{platform}/{pass_record.serial}?" + urlencode(
                {"t": token}
            )
        except (WalletError, EmployeeSignature.DoesNotExist):
            continue
    return links


def _events_by_card(assignments, days: int = 30) -> dict:
    ids = [row.pk for row in assignments]
    if not ids:
        return {}
    since = timezone.now() - timezone.timedelta(days=days)
    rows = (
        PublicCardEvent.objects.filter(assignment_id__in=ids, created_at__gte=since)
        .values("assignment_id", "event")
        .annotate(total=Count("id"))
    )
    result: dict[int, dict[str, int]] = {}
    for row in rows:
        result.setdefault(row["assignment_id"], {})[row["event"]] = row["total"]
    return result


def _public_urls(assignments, base: str) -> None:
    for assignment in assignments:
        assignment.public_url = (
            absolute_url(assignment.public_path, base) if assignment.card_is_live else ""
        )


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------
@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="dashboard")
def dashboard(request):
    ensure_starter_content()
    base = public_base_url(request)
    assignments = EmployeeSignature.objects.select_related("employee", "template", "banner")
    active_assignments = assignments.filter(signature_status="active").count()
    live_cards = (
        assignments.filter(
            public_enabled=True,
            employee__status="active",
        )
        .exclude(employee__employment_status__in=["terminated", "resigned", "retired"])
        .count()
    )
    pending_tasks = SignatureSyncTask.objects.filter(status="pending").count()
    stale = assignments.filter(sync_state__in=["stale", "failed"]).count()
    campaigns = list(SignatureBanner.objects.filter(status="active"))
    live_campaigns = sum(1 for row in campaigns if row.live())
    since = timezone.now() - timezone.timedelta(days=30)
    event_totals = {
        row["event"]: row["total"]
        for row in PublicCardEvent.objects.filter(created_at__gte=since)
        .values("event")
        .annotate(total=Count("id"))
    }
    top_cards = (
        assignments.filter(card_events__created_at__gte=since)
        .annotate(reveals=Count("card_events", filter=Q(card_events__event="reveal")))
        .filter(reveals__gt=0)
        .order_by("-reveals")[:5]
    )
    for row in top_cards:
        row.public_url = absolute_url(row.public_path, base) if row.card_is_live else ""
    integrations = list(SignatureIntegration.objects.all().order_by("provider"))
    for row in integrations:
        row.connected = row.is_connected
    recent_deployments = list(
        SignatureDeployment.objects.select_related("assignment__employee")[:8]
    )
    return render(
        request,
        "signatures/dashboard.html",
        _context(
            request,
            "dashboard",
            page_title="Signatures & digital cards",
            stats={
                "active": active_assignments,
                "live_cards": live_cards,
                "pending": pending_tasks,
                "stale": stale,
                "live_campaigns": live_campaigns,
                "reviews": event_totals.get("reveal", 0),
                "wallet_downloads": event_totals.get("wallet", 0),
                "downloads": event_totals.get("download", 0),
            },
            recent_deployments=recent_deployments,
            integrations=integrations,
            has_connected_mailbox=any(row.connected for row in integrations),
            top_cards=top_cards,
            wallet=wallet_status(),
            has_assignments=active_assignments > 0,
            templates_ready=SignatureTemplate.objects.filter(status="active").exists(),
            base_url=base,
        ),
    )


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------
@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="templates")
def template_list(request):
    ensure_starter_content()
    rows = SignatureTemplate.objects.select_related("logo", "default_banner").annotate(
        usage=Count("assignments", distinct=True)
    )
    return render(
        request,
        "signatures/templates.html",
        _context(request, "templates", page_title="Signature templates", templates=rows),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="templates")
def template_form(request, pk=None):
    ensure_starter_content()
    instance = get_object_or_404(SignatureTemplate, pk=pk) if pk else None
    created = instance is None
    if request.method == "POST":
        form = SignatureTemplateForm(request.POST, request.FILES, instance=instance)
        form.user_id = request.user.id
        if form.is_valid():
            with transaction.atomic():
                template = form.save()
                queued = 0 if created else queue_template_change(template, request.user.id)
                record_audit(
                    request.user.id,
                    "signatures.template.create" if created else "signatures.template.update",
                    table="signature_templates",
                    record_id=template.pk,
                    new={
                        "name": template.name,
                        "layout": template.layout,
                        "version": template.version,
                        "queued": queued,
                    },
                    request=request,
                )
            messages.success(
                request,
                f"Template saved ({template.version} revision"
                f"{'s' if template.version != 1 else ''})."
                + (f" {queued} signature(s) queued for an update." if queued else ""),
            )
            return redirect("signatures_template_edit", pk=template.pk)
    else:
        form = SignatureTemplateForm(instance=instance)
        form.user_id = request.user.id
    preview_html, preview_error = (
        _template_preview(instance, request) if instance is not None else ("", "")
    )
    return render(
        request,
        "signatures/template_form.html",
        _context(
            request,
            "templates",
            page_title="New signature template" if created else f"Edit {instance.name}",
            form=form,
            template=instance,
            created=created,
            preview_html=preview_html,
            preview_error=preview_error,
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="templates")
@require_POST
def template_toggle(request, pk):
    template = get_object_or_404(SignatureTemplate, pk=pk)
    action = request.POST.get("action", "archive")
    if action == "activate":
        template.status = "active"
        template.save()
        queued = queue_template_change(template, request.user.id)
        messages.success(request, f"Template activated. {queued} signature(s) queued.")
    else:
        template.status = "archived"
        template.save()
        messages.success(request, "Template archived. Existing signatures keep their copy.")
    record_audit(
        request.user.id,
        "signatures.template.status",
        table="signature_templates",
        record_id=template.pk,
        new={"status": template.status},
        request=request,
    )
    return redirect("signatures_templates")


# ---------------------------------------------------------------------------
# Banners
# ---------------------------------------------------------------------------
@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="banners")
def banner_list(request):
    rows = list(
        SignatureBanner.objects.select_related("image").annotate(
            usage=Count("assignments", distinct=True)
        )
    )
    for row in rows:
        row.is_live = row.live()
    return render(
        request,
        "signatures/banners.html",
        _context(request, "banners", page_title="Campaign banners", banners=rows),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="banners")
def banner_form(request, pk=None):
    instance = get_object_or_404(SignatureBanner, pk=pk) if pk else None
    created = instance is None
    if request.method == "POST":
        form = SignatureBannerForm(request.POST, request.FILES, instance=instance)
        form.user_id = request.user.id
        if form.is_valid():
            with transaction.atomic():
                banner = form.save()
                queued = queue_banner_change(banner, request.user.id) if not created else 0
                record_audit(
                    request.user.id,
                    "signatures.banner.create" if created else "signatures.banner.update",
                    table="signature_banners",
                    record_id=banner.pk,
                    new={"name": banner.name, "link_url": banner.link_url, "queued": queued},
                    request=request,
                )
            messages.success(
                request,
                "Campaign saved."
                + (f" {queued} signature(s) queued for an update." if queued else ""),
            )
            return redirect("signatures_banners")
    else:
        form = SignatureBannerForm(instance=instance)
        form.user_id = request.user.id
    return render(
        request,
        "signatures/banner_form.html",
        _context(
            request,
            "banners",
            page_title="New campaign banner" if created else f"Edit {instance.name}",
            form=form,
            banner=instance,
            created=created,
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="banners")
@require_POST
def banner_toggle(request, pk):
    banner = get_object_or_404(SignatureBanner, pk=pk)
    banner.status = "paused" if banner.status == "active" else "active"
    banner.updated_at = timezone.now()
    banner.save(update_fields=["status", "updated_at"])
    queued = queue_banner_change(banner, request.user.id)
    record_audit(
        request.user.id,
        "signatures.banner.status",
        table="signature_banners",
        record_id=banner.pk,
        new={"status": banner.status, "queued": queued},
        request=request,
    )
    messages.success(request, f"Campaign {banner.get_status_display().lower()}.")
    return redirect("signatures_banners")


# ---------------------------------------------------------------------------
# Employees and cards
# ---------------------------------------------------------------------------
@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="employees")
def employee_list(request):
    ensure_starter_content()
    base = public_base_url(request)
    queryset = EmployeeSignature.objects.select_related("employee", "template", "banner")
    query = (request.GET.get("q") or "").strip()
    if query:
        queryset = queryset.filter(
            Q(employee__first_name__icontains=query)
            | Q(employee__last_name__icontains=query)
            | Q(employee__employee_code__icontains=query)
            | Q(display_name__icontains=query)
            | Q(email__icontains=query)
        )
    status = request.GET.get("status") or ""
    if status in {"draft", "active", "disabled"}:
        queryset = queryset.filter(signature_status=status)
    sync = request.GET.get("sync") or ""
    if sync in {"pending", "synced", "stale", "manual", "failed"}:
        queryset = queryset.filter(sync_state=sync)
    template_id = request.GET.get("template") or ""
    if template_id.isdigit():
        queryset = queryset.filter(template_id=int(template_id))
    page = paginate(request, queryset, PAGE_SIZE)
    event_map = _events_by_card(page.object_list)
    for assignment in page:
        assignment.event_counts = event_map.get(assignment.pk, {})
    _public_urls(page.object_list, base)
    return render(
        request,
        "signatures/employees.html",
        _context(
            request,
            "employees",
            page_title="People & digital cards",
            page_obj=page,
            templates=SignatureTemplate.objects.filter(status="active"),
            query=query,
            status=status,
            sync=sync,
            template_id=template_id,
            base_url=base,
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="employees")
def bulk_assign(request):
    ensure_starter_content()
    if request.method == "POST":
        form = BulkAssignForm(request.POST)
        if form.is_valid():
            template = form.cleaned_data.get("template")
            banner = form.cleaned_data.get("banner")
            activate = form.cleaned_data.get("activate")
            create_cards = form.cleaned_data.get("create_cards")
            created = updated = queued = 0
            user_map = {
                user.email.lower(): user.pk
                for user in User.objects.filter(
                    email__in=[employee.email for employee in form.cleaned_data["employees"]]
                )
                if user.email
            }
            with transaction.atomic():
                for employee in form.cleaned_data["employees"]:
                    assignment, was_created = EmployeeSignature.objects.get_or_create(
                        employee=employee
                    )
                    created += int(was_created)
                    updated += int(not was_created)
                    if template is not None:
                        assignment.template = template
                    if banner is not None:
                        assignment.banner = banner
                    if create_cards:
                        assignment.public_enabled = True
                    if activate:
                        assignment.signature_status = "active"
                    if not assignment.user_id:
                        assignment.user_id = user_map.get((employee.email or "").lower())
                    assignment.save()
                    if assignment.signature_status == "active":
                        if queue_sync(
                            assignment,
                            trigger="manual",
                            reason="Bulk assignment",
                            actor_id=request.user.id,
                        ):
                            queued += 1
                    record_audit(
                        request.user.id,
                        "signatures.bulk.assign",
                        table="employee_signatures",
                        record_id=assignment.pk,
                        new={"employee": employee.pk, "template": assignment.template_id},
                        request=request,
                    )
            messages.success(
                request,
                f"{created} signature(s) created, {updated} updated, {queued} queued for delivery.",
            )
            return redirect("signatures_employees")
    else:
        form = BulkAssignForm()
    return render(
        request,
        "signatures/bulk_assign.html",
        _context(request, "employees", page_title="Assign signatures", form=form),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="employees")
def employee_form(request, pk=None, employee_id=None):
    ensure_starter_content()
    instance = get_object_or_404(
        EmployeeSignature.objects.select_related("employee"), pk=pk
    ) if pk else None
    created = instance is None
    initial = {}
    if created and employee_id:
        employee = get_object_or_404(Employee, pk=employee_id)
        if EmployeeSignature.objects.filter(employee=employee).exists():
            messages.info(request, "That employee already has a signature.")
            existing = EmployeeSignature.objects.filter(employee=employee).first()
            return redirect("signatures_employee", pk=existing.pk)
        initial["employee"] = employee
    if request.method == "POST":
        form = EmployeeSignatureForm(
            request.POST, request.FILES, instance=instance, initial=initial
        )
        form.user_id = request.user.id
        if form.is_valid():
            previous_status = instance.signature_status if instance is not None else ""
            with transaction.atomic():
                assignment = form.save(commit=False)
                if created:
                    assignment.created_by = request.user.id
                assignment.save()
                if assignment.signature_status == "active":
                    queue_sync(
                        assignment,
                        trigger="manual",
                        reason="Signature activated",
                        actor_id=request.user.id,
                    )
                    refresh_wallet_passes(assignment)
                if assignment.signature_status == "disabled":
                    WalletPass.objects.filter(assignment=assignment).update(status="voided")
                record_audit(
                    request.user.id,
                    "signatures.assignment.create" if created else "signatures.assignment.update",
                    table="employee_signatures",
                    record_id=assignment.pk,
                    old={"status": previous_status} if previous_status else None,
                    new={
                        "status": assignment.signature_status,
                        "template": assignment.template_id,
                        "public_enabled": assignment.public_enabled,
                    },
                    request=request,
                )
            messages.success(request, "Signature details saved.")
            return redirect("signatures_employee", pk=assignment.pk)
    else:
        form = EmployeeSignatureForm(instance=instance, initial=initial)
        form.user_id = request.user.id
    return render(
        request,
        "signatures/employee_form.html",
        _context(
            request,
            "employees",
            page_title="New employee signature" if created else f"Edit {instance.resolved_display_name}",
            form=form,
            assignment=instance,
            created=created,
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="employees")
def employee_detail(request, pk):
    assignment = get_object_or_404(
        EmployeeSignature.objects.select_related(
            "employee", "template", "banner", "avatar", "employee__tenant"
        ),
        pk=pk,
    )
    base = public_base_url(request)
    try:
        rendered = render_signature(assignment, request=request)
        preview_error = ""
    except SignatureError as exc:
        rendered = None
        preview_error = str(exc)
    event_map = _events_by_card([assignment], days=90).get(assignment.pk, {})
    deployments = list(
        SignatureDeployment.objects.filter(assignment=assignment).order_by("-created_at")[:10]
    )
    tasks = list(SignatureSyncTask.objects.filter(assignment=assignment).order_by("-created_at")[:8])
    wallet = wallet_status()
    links = _wallet_links(assignment) if assignment.card_is_live else {}
    return render(
        request,
        "signatures/employee_detail.html",
        _context(
            request,
            "employees",
            page_title=assignment.resolved_display_name,
            assignment=assignment,
            rendered=rendered,
            preview_error=preview_error,
            events=event_map,
            deployments=deployments,
            tasks=tasks,
            wallet=wallet,
            wallet_links=links,
            base_url=base,
            public_url=absolute_url(assignment.public_path, base) if assignment.card_is_live else "",
            qr_data=_qr_data_uri(assignment, request) if assignment.card_is_live else "",
            providers=list(SignatureIntegration.objects.filter(status="connected")),
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="employees")
@require_POST
def employee_deploy(request, pk):
    assignment = get_object_or_404(EmployeeSignature, pk=pk)
    provider = request.POST.get("provider") or ""
    if provider not in PROVIDERS:
        provider = ""
    try:
        deployment = deploy_assignment(
            assignment,
            actor_id=request.user.id,
            provider=provider,
            request=request,
            base_url=public_base_url(request),
        )
    except SignatureError as exc:
        messages.error(request, str(exc))
    else:
        if deployment.status == "success":
            messages.success(request, deployment.message or "Signature deployed.")
        elif deployment.status == "manual":
            messages.info(request, deployment.message)
        else:
            messages.error(request, deployment.message or "Deployment failed.")
    return redirect("signatures_employee", pk=pk)


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="employees")
@require_POST
def employee_mark_manual(request, pk):
    assignment = get_object_or_404(EmployeeSignature, pk=pk)
    try:
        mark_manual_deployment(assignment, actor_id=request.user.id, request=request)
    except SignatureError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Marked as installed manually.")
    return redirect("signatures_employee", pk=pk)


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="employees")
@require_POST
def employee_toggle(request, pk):
    assignment = get_object_or_404(EmployeeSignature, pk=pk)
    if assignment.signature_status == "disabled":
        assignment.signature_status = "active"
        assignment.public_enabled = True
        assignment.save()
        queue_sync(
            assignment,
            trigger="manual",
            reason="Signature reactivated",
            actor_id=request.user.id,
        )
        messages.success(request, "Signature reactivated and queued.")
    else:
        disable_assignment(assignment, actor_id=request.user.id)
        messages.success(request, "Signature and public card disabled.")
    return redirect("signatures_employee", pk=pk)


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="employees")
@require_POST
def employee_rotate(request, pk):
    assignment = get_object_or_404(EmployeeSignature, pk=pk)
    old_token = assignment.public_token
    assignment.public_token = secrets.token_urlsafe(32)
    assignment.save(update_fields=["public_token", "updated_at"])
    record_audit(
        request.user.id,
        "signatures.card.rotate",
        table="employee_signatures",
        record_id=assignment.pk,
        old={"public_token": old_token[:8] + "…"},
        new={"public_token": assignment.public_token[:8] + "…"},
        request=request,
    )
    messages.success(request, "The public card link and QR code have been rotated.")
    return redirect("signatures_employee", pk=pk)


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="employees")
@require_POST
def employee_queue(request, pk):
    assignment = get_object_or_404(EmployeeSignature, pk=pk)
    if queue_sync(
        assignment,
        trigger="manual",
        reason="Requested by staff",
        actor_id=request.user.id,
    ):
        messages.success(request, "Added to the delivery queue.")
    else:
        messages.info(request, "Activate this signature before queueing a delivery.")
    return redirect("signatures_employee", pk=pk)


@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="employees")
def employee_vcard(request, pk):
    assignment = get_object_or_404(EmployeeSignature.objects.select_related("employee"), pk=pk)
    base = public_base_url(request)
    payload = build_vcard(assignment, base)
    record_audit(
        request.user.id,
        "signatures.card.vcard",
        table="employee_signatures",
        record_id=assignment.pk,
        request=request,
    )
    filename = (assignment.resolved_display_name or "contact").replace('"', "").replace("/", "-")
    response = HttpResponse(payload, content_type="text/vcard; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}.vcf"'
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return response


@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="employees")
def employee_qr(request, pk):
    assignment = get_object_or_404(EmployeeSignature.objects.select_related("employee"), pk=pk)
    if not assignment.card_is_live:
        raise Http404
    try:
        svg = segno.make(qr_url(assignment, public_base_url(request)), error="m").svg_inline(
            scale=5, border=2, dark="#0f172a"
        )
    except Exception as exc:
        return HttpResponse(str(exc), status=400, content_type="text/plain")
    response = HttpResponse(svg, content_type="image/svg+xml; charset=utf-8")
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


# ---------------------------------------------------------------------------
# Delivery queue and deployments
# ---------------------------------------------------------------------------
def _deployment_queryset(request):
    queryset = SignatureDeployment.objects.select_related("assignment__employee")
    status = request.GET.get("status") or ""
    if status in {"success", "failed", "manual", "skipped"}:
        queryset = queryset.filter(status=status)
    provider = request.GET.get("provider") or ""
    if provider in PROVIDERS:
        queryset = queryset.filter(provider=provider)
    query = (request.GET.get("q") or "").strip()
    if query:
        queryset = queryset.filter(
            Q(assignment__employee__first_name__icontains=query)
            | Q(assignment__employee__last_name__icontains=query)
            | Q(assignment__employee__employee_code__icontains=query)
        )
    return queryset


@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="deployments")
def deployment_list(request):
    page = paginate(request, _deployment_queryset(request), PAGE_SIZE)
    return render(
        request,
        "signatures/deployments.html",
        _context(
            request,
            "deployments",
            page_title="Signature deliveries",
            page_obj=page,
            status=request.GET.get("status", ""),
            provider=request.GET.get("provider", ""),
            query=request.GET.get("q", ""),
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="deployments")
def deployment_export(request):
    rows = _deployment_queryset(request)[:5000]
    data = [
        [
            timezone.localtime(row.created_at).strftime("%Y-%m-%d %H:%M"),
            row.assignment.employee.employee_code,
            row.assignment.resolved_display_name,
            row.provider,
            row.action,
            row.status,
            row.template_version,
            row.duration_ms,
            (row.message or "").replace("\n", " ")[:500],
        ]
        for row in rows
    ]
    return csv_response(
        "signature-deliveries.csv",
        [
            "Time",
            "Employee code",
            "Employee",
            "Provider",
            "Action",
            "Status",
            "Template version",
            "Duration (ms)",
            "Message",
        ],
        data,
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="deployments")
def sync_queue(request):
    queryset = SignatureSyncTask.objects.select_related("assignment__employee")
    status = request.GET.get("status") or ""
    if status in {"pending", "processing", "done", "failed", "skipped"}:
        queryset = queryset.filter(status=status)
    else:
        queryset = queryset.filter(status__in=["pending", "processing", "failed"])
    page = paginate(request, queryset, PAGE_SIZE)
    integrations = list(SignatureIntegration.objects.all().order_by("provider"))
    return render(
        request,
        "signatures/queue.html",
        _context(
            request,
            "queue",
            page_title="Delivery queue",
            page_obj=page,
            status=status,
            integrations=integrations,
            has_connected_mailbox=any(row.is_connected for row in integrations),
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="deployments")
@require_POST
def sync_queue_process(request):
    try:
        limit = max(1, min(int(request.POST.get("limit") or 20), 50))
    except (TypeError, ValueError):
        limit = 20
    output = StringIO()
    try:
        call_command(
            "sync_signatures",
            limit=limit,
            tenant=(getattr(request.tenant, "slug", "") if request.tenant else ""),
            stdout=output,
            stderr=output,
        )
    except Exception as exc:
        messages.error(request, f"The queue could not be processed: {exc}")
    else:
        messages.success(request, output.getvalue().strip() or "Queue processed.")
    return redirect("signatures_queue")


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="deployments")
@require_POST
def sync_task_retry(request, pk):
    task = get_object_or_404(SignatureSyncTask, pk=pk)
    task.status = "pending"
    task.attempts = 0
    task.available_at = timezone.now()
    task.last_error = ""
    task.save(update_fields=["status", "attempts", "available_at", "last_error"])
    messages.success(request, "Task queued for another attempt.")
    return redirect("signatures_queue")


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="deployments")
@require_POST
def sync_task_skip(request, pk):
    task = get_object_or_404(SignatureSyncTask, pk=pk)
    task.status = "skipped"
    task.processed_at = timezone.now()
    task.save(update_fields=["status", "processed_at"])
    messages.info(request, "Task skipped.")
    return redirect("signatures_queue")


# ---------------------------------------------------------------------------
# Mailbox integrations
# ---------------------------------------------------------------------------
@login_required
@module_access_required("signatures")
@permission_required("signatures", "manage", submodule="integrations")
def integration_list(request):
    ensure_starter_content()
    rows = list(SignatureIntegration.objects.all().order_by("provider"))
    for row in rows:
        row.has_client_secret = bool(row.client_secret)
        row.has_refresh_token = bool(row.refresh_token)
        row.has_bridge_secret = bool(row.bridge_secret)
    return render(
        request,
        "signatures/integrations.html",
        _context(
            request,
            "integrations",
            page_title="Mailbox connections",
            integrations=rows,
            providers=PROVIDERS,
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "manage", submodule="integrations")
def integration_form(request, provider):
    if provider not in PROVIDERS:
        raise Http404
    ensure_starter_content()
    integration, _ = SignatureIntegration.objects.get_or_create(
        provider=provider, defaults={"display_name": PROVIDERS[provider]}
    )
    if request.method == "POST":
        form = IntegrationForm(request.POST, instance=integration)
        if form.is_valid():
            with transaction.atomic():
                saved = form.save()
                saved.updated_at = timezone.now()
                saved.save(update_fields=["updated_at"])
                record_audit(
                    request.user.id,
                    "signatures.integration.update",
                    table="signature_integrations",
                    record_id=saved.pk,
                    new={
                        "provider": saved.provider,
                        "client_id": saved.client_id,
                        "auto_deploy": saved.auto_deploy,
                        "bridge_url": saved.bridge_url,
                        "secrets_changed": bool(
                            form.cleaned_data.get("client_secret")
                            or form.cleaned_data.get("bridge_secret")
                        ),
                    },
                    request=request,
                )
            messages.success(request, "Connection settings saved.")
            return redirect("signatures_integrations")
    else:
        form = IntegrationForm(instance=integration)
    return render(
        request,
        "signatures/integration_form.html",
        _context(
            request,
            "integrations",
            page_title=f"Connect {PROVIDERS[provider]}",
            form=form,
            integration=integration,
            provider=provider,
            provider_label=PROVIDERS[provider],
            has_secret=bool(integration.client_secret),
            has_refresh=bool(integration.refresh_token),
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "manage", submodule="integrations")
@require_POST
def integration_connect(request, provider):
    if provider not in PROVIDERS:
        raise Http404
    integration = get_object_or_404(SignatureIntegration, provider=provider)
    if not integration.client_id or not integration.client_secret_plain:
        messages.error(request, "Save the OAuth client ID and client secret first.")
        return redirect("signatures_integration_edit", provider=provider)
    state = secrets.token_urlsafe(32)
    request.session["signature_oauth_state"] = f"{provider}:{state}"
    redirect_uri = request.build_absolute_uri(
        reverse("signatures_oauth_callback", args=[provider])
    )
    url = providers.authorization_url(integration, redirect_uri, state)
    record_audit(
        request.user.id,
        "signatures.integration.connect",
        table="signature_integrations",
        record_id=integration.pk,
        new={"provider": provider},
        request=request,
    )
    return HttpResponseRedirect(url)


@login_required
@module_access_required("signatures")
@permission_required("signatures", "manage", submodule="integrations")
def integration_callback(request, provider):
    if provider not in PROVIDERS:
        raise Http404
    expected = request.session.pop("signature_oauth_state", "")
    state = request.GET.get("state", "")
    if not expected or state != expected or not expected.startswith(f"{provider}:"):
        messages.error(request, "That connection attempt expired. Please try again.")
        return redirect("signatures_integrations")
    integration = get_object_or_404(SignatureIntegration, provider=provider)
    if request.GET.get("error"):
        detail = request.GET.get("error_description") or request.GET.get("error")
        integration.mark_error(detail)
        messages.error(request, f"The provider declined the connection: {detail}")
        return redirect("signatures_integration_edit", provider=provider)
    code = request.GET.get("code", "")
    if not code:
        messages.error(request, "The provider did not return an authorization code.")
        return redirect("signatures_integration_edit", provider=provider)
    redirect_uri = request.build_absolute_uri(
        reverse("signatures_oauth_callback", args=[provider])
    )
    try:
        token = providers.exchange_code(integration, code, redirect_uri)
        email = providers.fetch_account_email(integration, token)
    except providers.ProviderError as exc:
        integration.mark_error(str(exc))
        messages.error(request, str(exc))
        return redirect("signatures_integration_edit", provider=provider)
    integration.account_email = email
    integration.status = "connected"
    integration.last_connected_at = timezone.now()
    integration.last_error = ""
    integration.updated_at = timezone.now()
    integration.save(
        update_fields=[
            "account_email",
            "status",
            "last_connected_at",
            "last_error",
            "updated_at",
        ]
    )
    record_audit(
        request.user.id,
        "signatures.integration.connected",
        table="signature_integrations",
        record_id=integration.pk,
        new={"provider": provider, "account_email": email},
        request=request,
    )
    messages.success(request, f"{PROVIDERS[provider]} connected as {email or 'the approved account'}.")
    return redirect("signatures_integration_edit", provider=provider)


@login_required
@module_access_required("signatures")
@permission_required("signatures", "manage", submodule="integrations")
@require_POST
def integration_test(request, provider):
    if provider not in PROVIDERS:
        raise Http404
    integration = get_object_or_404(SignatureIntegration, provider=provider)
    try:
        email, note = providers.test_connection(integration)
    except providers.ProviderError as exc:
        integration.mark_error(str(exc))
        messages.error(request, str(exc))
    else:
        integration.account_email = email
        integration.status = "connected"
        integration.last_error = ""
        integration.last_connected_at = timezone.now()
        integration.updated_at = timezone.now()
        integration.save(
            update_fields=[
                "account_email",
                "status",
                "last_error",
                "last_connected_at",
                "updated_at",
            ]
        )
        messages.success(request, note)
    return redirect("signatures_integration_edit", provider=provider)


@login_required
@module_access_required("signatures")
@permission_required("signatures", "manage", submodule="integrations")
@require_POST
def integration_disconnect(request, provider):
    if provider not in PROVIDERS:
        raise Http404
    integration = get_object_or_404(SignatureIntegration, provider=provider)
    integration.refresh_token = ""
    integration.status = "disconnected"
    integration.last_error = ""
    integration.updated_at = timezone.now()
    integration.save(update_fields=["refresh_token", "status", "last_error", "updated_at"])
    record_audit(
        request.user.id,
        "signatures.integration.disconnect",
        table="signature_integrations",
        record_id=integration.pk,
        new={"provider": provider},
        request=request,
    )
    messages.success(request, f"{PROVIDERS[provider]} disconnected.")
    return redirect("signatures_integrations")


# ---------------------------------------------------------------------------
# Settings, public cards and wallet designs
# ---------------------------------------------------------------------------
@login_required
@module_access_required("signatures")
@permission_required("signatures", "manage", submodule="settings")
def settings_page(request):
    ensure_starter_content()
    values = get_company_settings()
    public_form = PublicCardSettingsForm(initial_settings=values)
    apple_form = AppleWalletForm(initial_settings=values)
    google_form = GoogleWalletForm(initial_settings=values)
    if request.method == "POST":
        form_name = request.POST.get("form_name", "")
        if form_name == "public":
            public_form = PublicCardSettingsForm(request.POST, initial_settings=values)
            form = public_form
            if form.is_valid():
                with transaction.atomic():
                    form.save()
                    record_audit(
                        request.user.id,
                        "signatures.settings.public",
                        table="company_settings",
                        record_id=None,
                        new={
                            "signature_public_base_url": form.cleaned_data.get(
                                "signature_public_base_url", ""
                            ),
                            "turnstile_configured": bool(
                                form.cleaned_data.get("turnstile_site_key")
                            ),
                        },
                        request=request,
                    )
                messages.success(request, "Public card settings saved.")
                return redirect("signatures_settings")
        elif form_name == "apple":
            apple_form = AppleWalletForm(request.POST, request.FILES, initial_settings=values)
            form = apple_form
            if form.is_valid():
                with transaction.atomic():
                    form.save()
                    record_audit(
                        request.user.id,
                        "signatures.settings.apple",
                        table="company_settings",
                        record_id=None,
                        new={"certificate_uploaded": bool(form.cleaned_data.get("certificate_file"))},
                        request=request,
                    )
                messages.success(request, "Apple Wallet settings saved.")
                return redirect("signatures_settings")
        elif form_name == "google":
            google_form = GoogleWalletForm(request.POST, initial_settings=values)
            form = google_form
            if form.is_valid():
                with transaction.atomic():
                    form.save()
                    record_audit(
                        request.user.id,
                        "signatures.settings.google",
                        table="company_settings",
                        record_id=None,
                        new={
                            "issuer_id": form.cleaned_data.get("google_wallet_issuer_id", ""),
                            "key_rotated": bool(
                                form.cleaned_data.get("google_wallet_private_key")
                            ),
                        },
                        request=request,
                    )
                messages.success(request, "Google Wallet settings saved.")
                return redirect("signatures_settings")
        else:
            messages.error(request, "Unknown settings form.")
            return redirect("signatures_settings")
    return render(
        request,
        "signatures/settings.html",
        _context(
            request,
            "settings",
            page_title="Signature settings",
            public_form=public_form,
            apple_form=apple_form,
            google_form=google_form,
            values=values,
            turnstile_configured=bool(
                values.get("turnstile_site_key") and values.get("turnstile_secret_key")
            ),
            wallet=wallet_status(),
            apple_certificate_set=bool(values.get("apple_wallet_certificate")),
            google_key_set=bool(values.get("google_wallet_private_key")),
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "view", submodule="wallet")
def wallet_design_list(request):
    ensure_starter_content()
    rows = WalletDesign.objects.select_related("logo").annotate(
        pass_count=Count("passes", distinct=True)
    )
    return render(
        request,
        "signatures/wallet_designs.html",
        _context(
            request,
            "wallet",
            page_title="Wallet card designs",
            designs=rows,
            wallet=wallet_status(),
        ),
    )


@login_required
@module_access_required("signatures")
@permission_required("signatures", "edit", submodule="wallet")
def wallet_design_form(request, pk=None):
    instance = get_object_or_404(WalletDesign, pk=pk) if pk else None
    created = instance is None
    if request.method == "POST":
        form = WalletDesignForm(request.POST, request.FILES, instance=instance)
        form.user_id = request.user.id
        if form.is_valid():
            with transaction.atomic():
                design = form.save()
                record_audit(
                    request.user.id,
                    "signatures.wallet.design.create" if created else "signatures.wallet.design.update",
                    table="signature_wallet_designs",
                    record_id=design.pk,
                    new={"name": design.name, "platform": design.platform},
                    request=request,
                )
            messages.success(request, "Wallet design saved.")
            return redirect("signatures_wallet_designs")
    else:
        form = WalletDesignForm(instance=instance)
        form.user_id = request.user.id
    return render(
        request,
        "signatures/wallet_form.html",
        _context(
            request,
            "wallet",
            page_title="New wallet design" if created else f"Edit {instance.name}",
            form=form,
            design=instance,
            created=created,
            wallet=wallet_status(),
        ),
    )
