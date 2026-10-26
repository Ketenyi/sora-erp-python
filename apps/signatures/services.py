"""Signature rendering, deployment queueing and workspace setup."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlparse

from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, dumps, loads
from django.db.models import F
from django.template import Context, Template
from django.template.exceptions import TemplateSyntaxError
from django.utils import timezone

from apps.core.models import AuditLog, Department, Employee
from apps.core.services import get_company_settings
from apps.core.tenancy import current_tenant
from apps.signatures.models import (
    EmployeeSignature,
    SignatureAsset,
    SignatureBanner,
    SignatureDeployment,
    SignatureIntegration,
    SignatureSyncTask,
    SignatureTemplate,
    WalletDesign,
    WalletPass,
)
from apps.signatures.sanitize import sanitize_signature_html

logger = logging.getLogger(__name__)

QR_SALT = "sora.signatures.card.qr"
VCARD_SALT = "sora.signatures.card.vcard"
BANNER_SALT = "sora.signatures.banner"


class SignatureError(RuntimeError):
    pass


@dataclass
class RenderedSignature:
    html: str
    text: str
    content_hash: str
    banner: SignatureBanner | None
    template_version: int


def normalize_base_url(value: str) -> str:
    candidate = (value or "").strip().rstrip("/")
    if not candidate:
        return ""
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    return candidate


def public_base_url(request=None) -> str:
    """Resolve the public origin used in outbound mail and QR codes."""

    company = get_company_settings()
    configured = normalize_base_url(company.get("signature_public_base_url", ""))
    if configured:
        return configured
    if request is not None:
        origin = request.build_absolute_uri("/").rstrip("/")
        if normalize_base_url(origin):
            return origin
    tenant = current_tenant()
    if tenant is not None and tenant.pk is not None:
        try:
            from apps.saas.models import TenantDomain

            domain = (
                TenantDomain.objects.filter(
                    tenant=tenant, status="verified", is_primary=True
                ).first()
                or TenantDomain.objects.filter(tenant=tenant, status="verified")
                .order_by("id")
                .first()
            )
            if domain is not None:
                return f"https://{domain.hostname}"
        except Exception:
            pass
    env_base = normalize_base_url(getattr(settings, "SORA_PUBLIC_BASE_URL", ""))
    if env_base:
        return env_base
    try:
        from apps.saas.domains import platform_origin

        return normalize_base_url(platform_origin())
    except Exception:
        return ""


def absolute_url(path: str, base: str) -> str:
    if not path:
        return ""
    if path.startswith(("http://", "https://")):
        return path
    if not base:
        return path
    return f"{base.rstrip('/')}/{path.lstrip('/')}"


def asset_url(asset: SignatureAsset | None, base: str) -> str:
    if asset is None:
        return ""
    return absolute_url(f"/signature-assets/{asset.public_token}", base)


def _banner_choice(assignment: EmployeeSignature, template: SignatureTemplate, at=None) -> SignatureBanner | None:
    at = at or timezone.now()
    if assignment.banner_id and assignment.banner and assignment.banner.live(at):
        return assignment.banner
    if template.default_banner_id and template.default_banner and template.default_banner.live(at):
        return template.default_banner
    candidates = [row for row in SignatureBanner.objects.filter(status="active") if row.live(at)]
    if not candidates:
        return None
    total = sum(max(row.weight, 1) for row in candidates)
    pick = int(hashlib.sha256(f"{assignment.pk}:{date.today().isoformat()}".encode()).hexdigest(), 16) % total
    for row in candidates:
        pick -= max(row.weight, 1)
        if pick < 0:
            return row
    return candidates[-1]


def banner_markup(banner: SignatureBanner, assignment: EmployeeSignature, base: str) -> str:
    if banner is None:
        return ""
    image = asset_url(banner.image, base)
    if not image:
        return ""
    image_path = image
    alt = (banner.alt_text or banner.campaign or banner.name or "").replace('"', "")
    width = 520
    height = ""
    if banner.image and banner.image.width and banner.image.height:
        width = min(520, banner.image.width)
        height = int(banner.image.height * (width / banner.image.width))
        height = f' height="{height}"'
    img = (
        f'<img src="{image_path}" alt="{alt}" width="{width}"{height} '
        'style="display:block; width:100%; max-width:520px; height:auto; border:0;">'
    )
    if not banner.link_url:
        return img
    token = dumps(
        {"banner": banner.pk, "assignment": assignment.public_token},
        salt=BANNER_SALT,
        compress=True,
    )
    click_url = absolute_url(f"/s/b/{banner.pk}", base) + "?t=" + token
    return (
        f'<a href="{click_url}" target="_blank" rel="noopener noreferrer nofollow" '
        f'style="display:block; max-width:520px; border:0; text-decoration:none;">{img}</a>'
    )


def _department_name(employee: Employee) -> str:
    if not employee.department_id:
        return ""
    department = Department.objects.filter(pk=employee.department_id).first()
    return getattr(department, "department_name", "") or ""


def signature_context(
    assignment: EmployeeSignature,
    template: SignatureTemplate,
    *,
    base: str,
    banner: SignatureBanner | None = None,
) -> dict:
    company = get_company_settings()
    employee = assignment.employee
    public_path = assignment.public_path if assignment.card_is_live else ""
    public_url = absolute_url(public_path, base)
    logo = template.logo or assignment.avatar
    context = {
        "full_name": assignment.resolved_display_name,
        "first_name": employee.first_name or assignment.resolved_display_name.split(" ")[0],
        "last_name": employee.last_name or "",
        "job_title": assignment.resolved_job_title,
        "department": _department_name(employee),
        "email": assignment.resolved_email,
        "phone": assignment.resolved_phone,
        "website": assignment.website or company.get("company_website", ""),
        "calendar_url": assignment.calendar_url,
        "pronouns": assignment.pronouns,
        "tagline": assignment.tagline,
        "company_name": company.get("company_name", ""),
        "company_address": company.get("company_address", ""),
        "company_phone": company.get("company_phone", ""),
        "company_email": company.get("company_email", ""),
        "company_website": company.get("company_website", ""),
        "company_pin": company.get("company_pin", ""),
        "accent_color": template.accent_color,
        "ink_color": template.ink_color,
        "background_color": template.background_color,
        "font_family": template.font_family,
        "logo_url": asset_url(logo, base),
        "avatar_url": asset_url(assignment.avatar, base),
        "public_card_url": public_url,
        "disclaimer": company.get("signature_disclaimer", ""),
        "banner_html": banner_markup(banner, assignment, base),
        "banner_url": absolute_url(public_path, base),
        "year": timezone.localdate().year,
    }
    return context


def render_signature(
    assignment: EmployeeSignature,
    *,
    request=None,
    base_url: str = "",
    count_impression: bool = False,
) -> RenderedSignature:
    template = assignment.template
    if template is None or template.status != "active":
        template = (
            SignatureTemplate.objects.filter(status="active", is_default=True).first()
            or SignatureTemplate.objects.filter(status="active").first()
        )
    if template is None:
        raise SignatureError("Choose an active signature template first.")

    base = normalize_base_url(base_url) or public_base_url(request)
    banner = _banner_choice(assignment, template)
    context = signature_context(assignment, template, base=base, banner=banner)
    try:
        html_source = Template(template.html_template).render(Context(context, autoescape=True))
        text_source = template.text_template or (
            "{{ full_name }}\n{{ job_title }}\n{{ company_name }}\n{{ email }} · {{ phone }}"
        )
        text = Template(text_source).render(Context(context, autoescape=False)).strip()
    except TemplateSyntaxError as exc:
        raise SignatureError(f"The template contains invalid syntax: {exc}") from exc

    html = sanitize_signature_html(html_source)
    digest = hashlib.sha256(
        f"{template.version}:{html}:{text}:{banner.pk if banner else ''}".encode("utf-8")
    ).hexdigest()
    if count_impression and banner is not None:
        SignatureBanner.objects.filter(pk=banner.pk).update(impression_count=F("impression_count") + 1)
    return RenderedSignature(
        html=html,
        text=text,
        content_hash=digest,
        banner=banner,
        template_version=template.version,
    )


def _request_meta(request) -> tuple[str, str]:
    if request is None:
        return "", ""
    ip = (request.META.get("REMOTE_ADDR") or "")[:45]
    agent = (request.META.get("HTTP_USER_AGENT") or "")[:400]
    return ip, agent


def record_audit(
    user_id: int | None,
    action: str,
    *,
    table: str,
    record_id: int | None,
    old: dict | None = None,
    new: dict | None = None,
    request=None,
) -> None:
    ip, agent = _request_meta(request)
    try:
        AuditLog.objects.create(
            user_id=user_id or 0,
            action=action[:50],
            table_name=table[:50],
            record_id=record_id,
            old_data=json.dumps(old, default=str)[:20000] if old else "",
            new_data=json.dumps(new, default=str)[:20000] if new else "",
            ip_address=ip,
            user_agent=agent,
            created_at=timezone.now(),
        )
    except Exception:
        logger.exception("Could not write signature audit entry %s", action)


def queue_sync(
    assignment: EmployeeSignature,
    *,
    trigger: str,
    reason: str,
    actor_id: int | None = None,
) -> SignatureSyncTask | None:
    if assignment.signature_status != "active":
        return None
    assignment.sync_state = "stale"
    assignment.sync_revision = (assignment.sync_revision or 0) + 1
    assignment.save(update_fields=["sync_state", "sync_revision", "updated_at"])
    existing = assignment.sync_tasks.filter(status__in=["pending", "processing"]).first()
    if existing is not None:
        if existing.status == "pending":
            existing.trigger = trigger
            existing.reason = reason[:255]
            existing.save(update_fields=["trigger", "reason"])
        return existing
    return SignatureSyncTask.objects.create(
        assignment=assignment,
        trigger=trigger,
        reason=reason[:255],
        actor_id=actor_id,
    )


def queue_template_change(template: SignatureTemplate, actor_id: int | None = None) -> int:
    queued = 0
    for assignment in EmployeeSignature.objects.filter(
        template=template, signature_status="active"
    ).select_related("employee"):
        if queue_sync(
            assignment,
            trigger="template",
            reason=f"Template “{template.name}” was updated",
            actor_id=actor_id,
        ):
            queued += 1
    return queued


def queue_banner_change(banner: SignatureBanner, actor_id: int | None = None) -> int:
    queued = 0
    for assignment in EmployeeSignature.objects.filter(
        signature_status="active"
    ).filter(
        models_q_banner(banner)
    ).select_related("employee"):
        if queue_sync(
            assignment,
            trigger="banner",
            reason=f"Campaign “{banner.name}” changed",
            actor_id=actor_id,
        ):
            queued += 1
    return queued


def models_q_banner(banner: SignatureBanner):
    from django.db.models import Q

    return Q(banner=banner) | Q(template__default_banner=banner)


def deploy_assignment(
    assignment: EmployeeSignature,
    *,
    actor_id: int | None = None,
    provider: str = "",
    request=None,
    base_url: str = "",
    force: bool = False,
) -> SignatureDeployment:
    """Render and push a signature, recording every outcome."""

    if assignment.signature_status == "disabled" and not force:
        raise SignatureError("This signature is disabled. Activate it before deploying.")
    ip, agent = _request_meta(request)
    started = time.monotonic()
    assignment = (
        EmployeeSignature.objects.select_related("employee", "template", "banner", "tenant")
        .get(pk=assignment.pk)
    )

    try:
        rendered = render_signature(assignment, request=request, base_url=base_url, count_impression=True)
    except SignatureError as error:
        deployment = SignatureDeployment.objects.create(
            assignment=assignment,
            provider=provider,
            status="failed",
            message=str(error),
            actor_id=actor_id,
            ip_address=ip,
            user_agent=agent,
        )
        assignment.sync_state = "failed"
        assignment.last_error = str(error)
        assignment.save(update_fields=["sync_state", "last_error", "updated_at"])
        return deployment

    integrations = SignatureIntegration.objects.filter(status="connected").order_by("-auto_deploy", "provider")
    integration = None
    if provider:
        integration = integrations.filter(provider=provider).first()
    else:
        integration = integrations.first()

    if integration is None:
        deployment = SignatureDeployment.objects.create(
            assignment=assignment,
            provider=provider,
            action="deploy",
            status="manual",
            message=(
                "No connected mailbox provider. The signature is ready to copy or install "
                "manually from the employee page."
            ),
            duration_ms=int((time.monotonic() - started) * 1000),
            actor_id=actor_id,
            ip_address=ip,
            user_agent=agent,
            template_version=rendered.template_version,
            content_hash=rendered.content_hash,
        )
        assignment.sync_state = "manual"
        assignment.last_error = ""
        assignment.save(update_fields=["sync_state", "last_error", "updated_at"])
        record_audit(
            actor_id,
            "signatures.deploy.manual",
            table="employee_signatures",
            record_id=assignment.pk,
            new={"provider": "", "content_hash": rendered.content_hash},
            request=request,
        )
        return deployment

    from apps.signatures.providers import ProviderError, deploy_signature

    try:
        status_code, message = deploy_signature(
            integration,
            to_email=assignment.resolved_email,
            html=rendered.html,
            text=rendered.text,
            display_name=assignment.resolved_display_name,
            base_url=normalize_base_url(base_url) or public_base_url(request),
            extra={"template_version": rendered.template_version, "content_hash": rendered.content_hash},
        )
    except ProviderError as error:
        message = str(error)[:4000]
        deployment = SignatureDeployment.objects.create(
            assignment=assignment,
            provider=integration.provider,
            action="deploy",
            status="failed",
            message=message,
            duration_ms=int((time.monotonic() - started) * 1000),
            actor_id=actor_id,
            ip_address=ip,
            user_agent=agent,
            template_version=rendered.template_version,
            content_hash=rendered.content_hash,
        )
        assignment.sync_state = "failed"
        assignment.last_error = message
        assignment.save(update_fields=["sync_state", "last_error", "updated_at"])
        integration.last_error = message[:4000]
        integration.save(update_fields=["last_error", "updated_at"])
        record_audit(
            actor_id,
            "signatures.deploy.failed",
            table="employee_signatures",
            record_id=assignment.pk,
            new={"provider": integration.provider, "error": message},
            request=request,
        )
        return deployment

    now = timezone.now()
    deployment = SignatureDeployment.objects.create(
        assignment=assignment,
        provider=integration.provider,
        action="deploy",
        status="success",
        message=message or "Signature published.",
        response_code=status_code,
        duration_ms=int((time.monotonic() - started) * 1000),
        actor_id=actor_id,
        ip_address=ip,
        user_agent=agent,
        template_version=rendered.template_version,
        content_hash=rendered.content_hash,
    )
    assignment.sync_state = "synced"
    assignment.last_error = ""
    assignment.last_deployed_at = now
    assignment.deployed_version = rendered.template_version
    assignment.content_hash = rendered.content_hash
    assignment.save(
        update_fields=[
            "sync_state",
            "last_error",
            "last_deployed_at",
            "deployed_version",
            "content_hash",
            "updated_at",
        ]
    )
    integration.last_synced_at = now
    integration.last_error = ""
    integration.status = "connected"
    integration.save(update_fields=["last_synced_at", "last_error", "status", "updated_at"])
    SignatureSyncTask.objects.filter(
        assignment=assignment, status__in=["pending", "processing"]
    ).update(status="done", processed_at=now)
    record_audit(
        actor_id,
        "signatures.deploy",
        table="employee_signatures",
        record_id=assignment.pk,
        new={
            "provider": integration.provider,
            "content_hash": rendered.content_hash,
            "template_version": rendered.template_version,
        },
        request=request,
    )
    return deployment


def mark_manual_deployment(
    assignment: EmployeeSignature, *, actor_id: int | None = None, request=None
) -> SignatureDeployment:
    rendered = render_signature(assignment, request=request)
    deployment = SignatureDeployment.objects.create(
        assignment=assignment,
        provider="manual",
        action="manual",
        status="manual",
        message="Marked as installed manually.",
        actor_id=actor_id,
        template_version=rendered.template_version,
        content_hash=rendered.content_hash,
    )
    assignment.sync_state = "manual"
    assignment.deployed_version = rendered.template_version
    assignment.content_hash = rendered.content_hash
    assignment.last_deployed_at = timezone.now()
    assignment.save(
        update_fields=[
            "sync_state",
            "deployed_version",
            "content_hash",
            "last_deployed_at",
            "updated_at",
        ]
    )
    record_audit(
        actor_id,
        "signatures.deploy.manual",
        table="employee_signatures",
        record_id=assignment.pk,
        request=request,
    )
    return deployment


def refresh_wallet_passes(assignment: EmployeeSignature) -> int:
    return WalletPass.objects.filter(assignment=assignment, status="active").update(
        update_tag=F("update_tag") + 1
    )


def disable_assignment(assignment: EmployeeSignature, *, actor_id: int | None = None) -> None:
    assignment.signature_status = "disabled"
    assignment.public_enabled = False
    assignment.sync_state = "manual"
    assignment.save(
        update_fields=["signature_status", "public_enabled", "sync_state", "updated_at"]
    )
    WalletPass.objects.filter(assignment=assignment).update(status="voided")
    record_audit(
        actor_id,
        "signatures.disable",
        table="employee_signatures",
        record_id=assignment.pk,
    )


def employee_changed(employee: Employee, previous: dict) -> None:
    """Queue a refresh when HR data that appears on signatures changes."""

    tracked = {
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "email": employee.email,
        "phone": employee.phone,
        "job_title": employee.job_title,
        "department_id": employee.department_id,
        "position_id": employee.position_id,
        "status": employee.status,
        "employment_status": employee.employment_status,
    }
    changed = [field for field, value in tracked.items() if previous.get(field) != value]
    assignments = list(
        EmployeeSignature.objects.filter(employee=employee).select_related("employee")
    )
    if not assignments:
        return
    for assignment in assignments:
        if employee.status != "active" or employee.employment_status in {
            "terminated",
            "resigned",
            "retired",
        }:
            disable_assignment(assignment, actor_id=0)
            continue
        if changed:
            queue_sync(
                assignment,
                trigger="hr_change",
                reason="HR record changed: " + ", ".join(changed),
            )
            refresh_wallet_passes(assignment)


def build_vcard(assignment: EmployeeSignature, base: str = "") -> str:
    company = get_company_settings()
    employee = assignment.employee
    name = assignment.resolved_display_name
    parts = name.split(" ") if name else [""]
    first = employee.first_name or (parts[0] if parts else "")
    last = employee.last_name or (" ".join(parts[1:]) if len(parts) > 1 else "")
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"N:{_vcard_escape(last)};{_vcard_escape(first)};;;",
        f"FN:{_vcard_escape(name)}",
        f"ORG:{_vcard_escape(company.get('company_name', ''))}",
    ]
    if assignment.resolved_job_title:
        lines.append(f"TITLE:{_vcard_escape(assignment.resolved_job_title)}")
    if assignment.resolved_email:
        lines.append(f"EMAIL;TYPE=WORK,INTERNET:{_vcard_escape(assignment.resolved_email)}")
    if assignment.resolved_phone:
        lines.append(f"TEL;TYPE=WORK,VOICE:{_vcard_escape(assignment.resolved_phone)}")
    website = assignment.website or company.get("company_website", "")
    if website:
        lines.append(f"URL:{_vcard_escape(website)}")
    if assignment.card_is_live and base:
        lines.append(f"URL;TYPE=Digital card:{_vcard_escape(absolute_url(assignment.public_path, base))}")
    if company.get("company_address"):
        lines.append(f"ADR;TYPE=WORK:;;{_vcard_escape(company.get('company_address', ''))};;;;")
    if assignment.tagline:
        lines.append(f"NOTE:{_vcard_escape(assignment.tagline)}")
    lines.extend(
        [
            f"REV:{timezone.now().strftime('%Y%m%dT%H%M%SZ')}",
            f"UID:{assignment.public_token}@sora",
            "END:VCARD",
        ]
    )
    return _fold_vcard(lines)


def _vcard_escape(value: str) -> str:
    return (
        str(value or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _fold_vcard(lines: list[str]) -> str:
    folded = []
    for line in lines:
        while len(line.encode("utf-8")) > 73:
            cut = 73
            while cut > 0 and len(line[:cut].encode("utf-8")) > 73:
                cut -= 1
            folded.append(line[:cut])
            line = " " + line[cut:]
        folded.append(line)
    return "\r\n".join(folded) + "\r\n"


def qr_token(assignment: EmployeeSignature, at: date | None = None) -> str:
    at = at or timezone.localdate()
    return dumps({"card": assignment.public_token, "day": at.isoformat()}, salt=QR_SALT, compress=True)


def qr_url(assignment: EmployeeSignature, base: str) -> str:
    return absolute_url(assignment.public_path, base) + "?k=" + qr_token(assignment)


def verify_qr_token(assignment: EmployeeSignature, token: str) -> tuple[bool, bool]:
    """Return ``(valid, fresh)`` for a QR token (valid up to two days)."""

    try:
        payload = loads(token, salt=QR_SALT, max_age=60 * 60 * 48)
    except SignatureExpired:
        return False, False
    except BadSignature:
        return False, False
    if not isinstance(payload, dict) or payload.get("card") != assignment.public_token:
        return False, False
    try:
        day = date.fromisoformat(payload.get("day", ""))
    except ValueError:
        return False, False
    today = timezone.localdate()
    return True, (date.fromordinal(today.toordinal() - 1)) <= day <= today


def reveal_token(assignment: EmployeeSignature, purpose: str) -> str:
    return dumps(
        {"card": assignment.public_token, "purpose": purpose, "nonce": hashlib.sha256(f"{assignment.public_token}:{purpose}:{timezone.now().timestamp()}".encode()).hexdigest()[:16]},
        salt=VCARD_SALT,
        compress=True,
    )


def verify_reveal_token(assignment: EmployeeSignature, purpose: str, token: str) -> bool:
    try:
        payload = loads(token, salt=VCARD_SALT, max_age=60 * 20)
    except (SignatureExpired, BadSignature):
        return False
    return bool(
        isinstance(payload, dict)
        and payload.get("card") == assignment.public_token
        and payload.get("purpose") == purpose
    )


def banner_click_url_valid(token: str) -> dict | None:
    try:
        payload = loads(token, salt=BANNER_SALT, max_age=60 * 60 * 24 * 14)
    except (SignatureExpired, BadSignature):
        return None
    return payload if isinstance(payload, dict) else None


def ensure_starter_content() -> None:
    """Create editable starter records on first use of the module."""

    if SignatureTemplate.objects.exists():
        return
    company = get_company_settings()
    accent = company.get("primary_color") or "#126EF5"
    if current_tenant() is not None and getattr(current_tenant(), "primary_color", ""):
        accent = current_tenant().primary_color
    defaults = [
        {
            "name": "Modern signature",
            "description": "Gold rule, portrait logo and a compact contact block.",
            "layout": "modern",
            "is_default": True,
            "accent_color": accent,
            "html_template": _MODERN_TEMPLATE,
            "text_template": _MODERN_TEXT,
        },
        {
            "name": "Classic signature",
            "description": "Quiet typography for formal correspondence.",
            "layout": "classic",
            "is_default": False,
            "accent_color": "#0F172A",
            "html_template": _CLASSIC_TEMPLATE,
            "text_template": _MODERN_TEXT,
        },
        {
            "name": "Compact signature",
            "description": "A single-line layout for reply threads.",
            "layout": "compact",
            "is_default": False,
            "accent_color": accent,
            "html_template": _COMPACT_TEMPLATE,
            "text_template": _MODERN_TEXT,
        },
    ]
    for item in defaults:
        SignatureTemplate.objects.create(
            name=item["name"],
            description=item["description"],
            layout=item["layout"],
            html_template=item["html_template"],
            text_template=item["text_template"],
            accent_color=item["accent_color"],
            is_default=item["is_default"],
        )
    for provider, label in (
        ("microsoft", "Microsoft 365 mailbox"),
        ("google", "Google Workspace mailbox"),
    ):
        SignatureIntegration.objects.get_or_create(
            provider=provider, defaults={"display_name": label}
        )
    if not WalletDesign.objects.filter(platform="apple").exists():
        WalletDesign.objects.create(
            name="Corporate card",
            platform="apple",
            logo_text=company.get("company_name", "")[:40],
            organization_name=company.get("company_name", ""),
            description="Digital business card",
            background_color="#0F172A",
            foreground_color="#FFFFFF",
            label_color=accent,
            is_default=True,
        )
    if not WalletDesign.objects.filter(platform="google").exists():
        WalletDesign.objects.create(
            name="Corporate card",
            platform="google",
            logo_text=company.get("company_name", "")[:40],
            organization_name=company.get("company_name", ""),
            description="Digital business card",
            background_color="#0F172A",
            foreground_color="#FFFFFF",
            label_color=accent,
            is_default=True,
        )


_MODERN_TEMPLATE = """
<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse; font-family:{{ font_family }}; color:{{ ink_color }}; background-color:{{ background_color }}; max-width:560px;">
  <tr>
    <td valign="top" style="padding:2px 18px 2px 0; border-right:3px solid {{ accent_color }};">
      {% if logo_url %}<img src="{{ logo_url }}" alt="{{ company_name }}" width="86" style="display:block; width:86px; max-width:86px; height:auto; border:0;">{% endif %}
    </td>
    <td valign="top" style="padding:2px 0 2px 18px;">
      <div style="font-size:16px; font-weight:700; line-height:1.3; color:{{ ink_color }};">{{ full_name }}</div>
      {% if job_title %}<div style="font-size:11px; font-weight:700; letter-spacing:.6px; text-transform:uppercase; color:{{ accent_color }}; padding-top:3px;">{{ job_title }}</div>{% endif %}
      <div style="font-size:12px; color:#475569; padding-top:4px;">{{ company_name }}{% if department %} · {{ department }}{% endif %}</div>
      <div style="font-size:12px; color:#475569; padding-top:7px; line-height:1.7;">
        {% if phone %}<span style="padding-right:12px;">{{ phone }}</span>{% endif %}
        {% if email %}<a href="mailto:{{ email }}" style="color:{{ ink_color }}; text-decoration:none;">{{ email }}</a>{% endif %}
      </div>
      {% if website or public_card_url %}
      <div style="font-size:12px; padding-top:5px;">
        {% if website %}<a href="{{ website }}" style="color:{{ accent_color }}; text-decoration:none; font-weight:600;">{{ website }}</a>{% endif %}
        {% if public_card_url %}<span style="color:#cbd5e1; padding:0 6px;">|</span><a href="{{ public_card_url }}" style="color:{{ accent_color }}; text-decoration:none; font-weight:600;">Digital card</a>{% endif %}
      </div>
      {% endif %}
      {% if tagline %}<div style="font-size:11px; color:#64748b; padding-top:8px; font-style:italic;">{{ tagline }}</div>{% endif %}
    </td>
  </tr>
  {% if banner_html %}<tr><td colspan="2" style="padding-top:14px;">{{ banner_html|safe }}</td></tr>{% endif %}
  {% if disclaimer %}<tr><td colspan="2" style="padding-top:12px; font-size:9px; line-height:1.5; color:#94a3b8;">{{ disclaimer|linebreaksbr }}</td></tr>{% endif %}
</table>
"""

_CLASSIC_TEMPLATE = """
<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse; font-family:{{ font_family }}; color:{{ ink_color }}; background-color:{{ background_color }}; max-width:560px;">
  <tr><td style="padding-bottom:8px; border-bottom:1px solid {{ accent_color }};">
    <div style="font-size:16px; font-weight:700;">{{ full_name }}{% if pronouns %} <span style="font-size:11px; font-weight:400; color:#64748b;">({{ pronouns }})</span>{% endif %}</div>
    <div style="font-size:12px; color:#475569; padding-top:2px;">{{ job_title }}{% if department %} · {{ department }}{% endif %}</div>
  </td></tr>
  <tr><td style="padding-top:8px; font-size:12px; line-height:1.8; color:#475569;">
    <strong style="color:{{ ink_color }};">{{ company_name }}</strong><br>
    {% if phone %}{{ phone }}<br>{% endif %}
    {% if email %}<a href="mailto:{{ email }}" style="color:{{ accent_color }}; text-decoration:none;">{{ email }}</a>{% endif %}
    {% if website %}<br><a href="{{ website }}" style="color:{{ accent_color }}; text-decoration:none;">{{ website }}</a>{% endif %}
  </td></tr>
  {% if banner_html %}<tr><td style="padding-top:12px;">{{ banner_html|safe }}</td></tr>{% endif %}
  {% if disclaimer %}<tr><td style="padding-top:12px; font-size:9px; color:#94a3b8; line-height:1.5;">{{ disclaimer|linebreaksbr }}</td></tr>{% endif %}
</table>
"""

_COMPACT_TEMPLATE = """
<div style="font-family:{{ font_family }}; font-size:12px; color:{{ ink_color }}; line-height:1.6;">
  <strong>{{ full_name }}</strong>{% if job_title %} · <span style="color:{{ accent_color }};">{{ job_title }}</span>{% endif %}{% if company_name %} · {{ company_name }}{% endif %}<br>
  {% if phone %}{{ phone }}{% endif %}{% if phone and email %} · {% endif %}{% if email %}<a href="mailto:{{ email }}" style="color:{{ ink_color }}; text-decoration:none;">{{ email }}</a>{% endif %}{% if public_card_url %} · <a href="{{ public_card_url }}" style="color:{{ accent_color }}; text-decoration:none;">Digital card</a>{% endif %}
  {% if banner_html %}<div style="padding-top:8px;">{{ banner_html|safe }}</div>{% endif %}
</div>
"""

_MODERN_TEXT = """{{ full_name }}
{{ job_title }}{% if department %} · {{ department }}{% endif %}
{{ company_name }}
{{ phone }}{% if phone and email %} · {% endif %}{{ email }}
{% if website %}{{ website }}{% endif %}{% if public_card_url %}
Digital card: {{ public_card_url }}{% endif %}
{% if disclaimer %}
{{ disclaimer }}{% endif %}"""
