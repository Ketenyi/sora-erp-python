"""Public digital cards, rotating QR codes, banner links and wallet endpoints.

The public surface deliberately exposes no contact details in its initial
HTML. A visitor taps to reveal, subject to CSRF, honeypot, rate limits and an
optional Cloudflare Turnstile check. Every reveal, download and scan is stored
as privacy-safe telemetry with only a salted IP hash.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import mimetypes
import os
import re
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import segno
from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.db.models import F
from django.http import (
    FileResponse,
    Http404,
    HttpResponse,
    HttpResponseRedirect,
    JsonResponse,
)
from django.shortcuts import render
from django.utils import timezone
from django.utils._os import safe_join
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.core.crypto import decrypt_secret, encrypt_secret
from apps.core.models import Department
from apps.core.security import client_ip
from apps.core.services import get_company_settings
from apps.core.tenancy import tenant_context
from apps.core.uploads import media_path_tenant
from apps.signatures.models import (
    EmployeeSignature,
    PublicCardEvent,
    SignatureAsset,
    SignatureBanner,
    WalletDeviceRegistration,
    WalletPass,
)
from apps.signatures.services import (
    absolute_url,
    asset_url,
    banner_click_url_valid,
    build_vcard,
    public_base_url,
    qr_url,
    verify_qr_token,
    verify_reveal_token,
    reveal_token,
)
from apps.signatures.wallet import (
    WalletError,
    apple_configured,
    build_apple_pass,
    build_google_save_url,
    ensure_wallet_pass,
    google_configured,
    wallet_status,
)

logger = logging.getLogger(__name__)

REVEAL_WINDOW = timedelta(minutes=10)
REVEAL_CARD_LIMIT = 6
REVEAL_TENANT_LIMIT = 30
VIEW_DEDUPE = timedelta(minutes=15)
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

PUBLIC_CSP = (
    "default-src 'none'; "
    "img-src 'self' data:; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self' 'unsafe-inline' https://challenges.cloudflare.com; "
    "connect-src 'self' https://challenges.cloudflare.com; "
    "frame-src https://challenges.cloudflare.com; "
    "form-action 'self'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)


def _resolve_card(token: str) -> EmployeeSignature | None:
    return (
        EmployeeSignature.objects.all_tenants()
        .select_related("employee", "tenant", "template", "banner", "avatar")
        .filter(public_token=token)
        .first()
    )


def _ip_hash(request) -> str:
    raw = client_ip(request) or "unknown"
    return hashlib.sha256(
        f"{settings.SECRET_KEY}:{timezone.localdate().isoformat()}:{raw}".encode()
    ).hexdigest()


def _event(assignment: EmployeeSignature, event: str, request, detail: str = "") -> None:
    try:
        PublicCardEvent.objects.create(
            assignment=assignment,
            event=event,
            ip_hash=_ip_hash(request),
            user_agent=(request.META.get("HTTP_USER_AGENT") or "")[:255],
            referer=(request.META.get("HTTP_REFERER") or "")[:255],
            detail=(detail or "")[:255],
        )
    except Exception:
        logger.warning("Could not record public card event %s", event, exc_info=True)


def _color(value: str, fallback: str) -> str:
    candidate = (value or "").strip()
    return candidate if COLOR_RE.match(candidate) else fallback


def _readable_ink(color: str) -> str:
    raw = (color or "").lstrip("#")
    try:
        red, green, blue = (int(raw[index : index + 2], 16) for index in (0, 2, 4))
    except (ValueError, IndexError):
        return "#0B1220"
    luminance = 0.299 * red + 0.587 * green + 0.114 * blue
    return "#0B1220" if luminance > 150 else "#FFFFFF"


def _public_headers(response: HttpResponse) -> HttpResponse:
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    response["X-Robots-Tag"] = "noindex, nofollow, noarchive, nosnippet"
    response["Referrer-Policy"] = "no-referrer"
    response["Content-Security-Policy"] = PUBLIC_CSP
    return response


def _unavailable(request, status: int = 404):
    response = render(
        request,
        "signatures/public_unavailable.html",
        {"page_title": "Digital card unavailable"},
        status=status,
    )
    return _public_headers(response)


@never_cache
@require_GET
def public_card(request, token):
    card = _resolve_card(token)
    if card is None:
        return _unavailable(request)
    with tenant_context(card.tenant):
        if not card.card_is_live:
            return _unavailable(request)
        base = public_base_url(request)
        company = get_company_settings()
        qr_fresh = False
        qr_value = request.GET.get("k", "")
        if qr_value:
            valid, fresh = verify_qr_token(card, qr_value)
            if valid and fresh:
                qr_fresh = True
            else:
                _event(card, "stale_qr", request, "expired or invalid QR token")
        recent_view = PublicCardEvent.objects.filter(
            assignment=card,
            event="view",
            ip_hash=_ip_hash(request),
            created_at__gte=timezone.now() - VIEW_DEDUPE,
        ).exists()
        if not recent_view:
            _event(card, "view", request, "qr" if qr_fresh else "link")
        employee = card.employee
        department = (
            Department.objects.filter(pk=employee.department_id).first()
            if employee.department_id
            else None
        )
        tenant_accent = getattr(card.tenant, "primary_color", "") or ""
        accent = _color(
            card.card_accent or tenant_accent or company.get("primary_color", ""),
            "#126EF5",
        )
        background = _color(card.card_background, "#0B1220")
        foreground = _color(card.card_text, "#F8FAFC")
        turnstile_site_key = company.get("turnstile_site_key", "")
        reveal_available = card.reveal_mode != "tap_turnstile" or bool(
            turnstile_site_key and company.get("turnstile_secret_key")
        )
        response = render(
            request,
            "signatures/public_card.html",
            {
                "page_title": f"{card.resolved_display_name} · {company.get('company_name', '')}",
                "assignment": card,
                "company_name": company.get("company_name", ""),
                "display_name": card.resolved_display_name,
                "job_title": card.resolved_job_title,
                "department": getattr(department, "department_name", ""),
                "initials": card.initials,
                "tagline": card.tagline,
                "headline": card.card_headline,
                "bio": card.card_bio,
                "avatar_url": asset_url(card.avatar, base),
                "logo_url": asset_url(
                    card.template.logo if card.template_id else None, base
                ),
                "accent": accent,
                "accent_ink": _readable_ink(accent),
                "background": background,
                "foreground": foreground,
                "reveal_mode": card.reveal_mode,
                "turnstile_site_key": turnstile_site_key,
                "reveal_available": reveal_available,
                "qr_fresh": qr_fresh,
                "has_contact": bool(
                    card.resolved_email or card.resolved_phone or card.website
                ),
            },
        )
        return _public_headers(response)


def _same_origin(request) -> bool:
    origin = request.headers.get("Origin")
    if not origin:
        return True
    parsed = urlparse(origin)
    return parsed.scheme == request.scheme and parsed.netloc == request.get_host()


def _verify_turnstile(secret: str, token: str, ip: str, expected_host: str) -> bool:
    if not secret or not token:
        return False
    body = urlencode(
        {
            "secret": secret,
            "response": token,
            "remoteip": ip,
        }
    ).encode()
    request = Request(
        "https://challenges.cloudflare.com/turnstile/v0/siteverify",
        data=body,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read(20_000).decode("utf-8", "replace"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        logger.warning("Turnstile verification could not be completed", exc_info=True)
        return False
    if not isinstance(payload, dict) or not payload.get("success"):
        return False
    hostname = str(payload.get("hostname") or "").split(":")[0].lower()
    expected = (expected_host or "").split(":")[0].lower()
    return not hostname or not expected or hostname == expected


def _rate_limited(assignment: EmployeeSignature, request) -> bool:
    window_start = timezone.now() - REVEAL_WINDOW
    fingerprint = _ip_hash(request)
    card_count = PublicCardEvent.objects.filter(
        assignment=assignment,
        event="reveal",
        ip_hash=fingerprint,
        created_at__gte=window_start,
    ).count()
    tenant_count = PublicCardEvent.objects.filter(
        tenant=assignment.tenant,
        event="reveal",
        ip_hash=fingerprint,
        created_at__gte=window_start,
    ).count()
    return card_count >= REVEAL_CARD_LIMIT or tenant_count >= REVEAL_TENANT_LIMIT


def _wallet_reveal_links(assignment: EmployeeSignature, base: str) -> dict:
    links = {}
    status = wallet_status()
    for platform in ("apple", "google"):
        if not status.get(platform):
            continue
        try:
            pass_record = ensure_wallet_pass(assignment, platform)
            token = reveal_token(assignment, f"wallet:{platform}")
            links[platform] = absolute_url(f"/wallet/{platform}/{pass_record.serial}", base) + "?" + urlencode({"t": token})
        except WalletError:
            continue
    return links


@never_cache
@require_POST
def public_reveal(request, token):
    card = _resolve_card(token)
    if card is None:
        return JsonResponse({"ok": False, "error": "unavailable"}, status=404)
    with tenant_context(card.tenant):
        if not card.card_is_live:
            return JsonResponse({"ok": False, "error": "unavailable"}, status=404)
        if not _same_origin(request):
            _event(card, "bot_blocked", request, "cross-origin reveal")
            return JsonResponse({"ok": False, "error": "verification_failed"}, status=403)
        if (request.POST.get("company_website") or "").strip():
            _event(card, "bot_blocked", request, "honeypot")
            return JsonResponse({"ok": False, "error": "verification_failed"}, status=400)
        if _rate_limited(card, request):
            _event(card, "blocked", request, "reveal rate limit")
            response = JsonResponse(
                {"ok": False, "error": "rate_limited", "retry_after": 600}, status=429
            )
            response["Retry-After"] = "600"
            return _public_headers(response)
        company = get_company_settings()
        if card.reveal_mode == "tap_turnstile":
            secret = decrypt_secret(company.get("turnstile_secret_key", ""))
            response_token = request.POST.get("cf-turnstile-response", "")
            if not secret or not response_token:
                _event(card, "bot_blocked", request, "missing human check")
                return JsonResponse(
                    {"ok": False, "error": "verification_required"}, status=400
                )
            if not _verify_turnstile(
                secret, response_token, client_ip(request), request.get_host()
            ):
                _event(card, "bot_blocked", request, "turnstile rejected")
                return JsonResponse(
                    {"ok": False, "error": "verification_failed"}, status=400
                )
        _event(card, "reveal", request, "turnstile" if card.reveal_mode == "tap_turnstile" else "tap")
        base = public_base_url(request)
        contact = {}
        if card.resolved_email:
            contact["email"] = card.resolved_email
        if card.resolved_phone:
            contact["phone"] = card.resolved_phone
        if card.website:
            contact["website"] = card.website
        if card.calendar_url:
            contact["calendar_url"] = card.calendar_url
        vcard_url = absolute_url(card.public_path, base) + "/vcard?" + urlencode(
            {"t": reveal_token(card, "vcard")}
        )
        response = JsonResponse(
            {
                "ok": True,
                "contact": contact,
                "vcard_url": vcard_url,
                "wallet": _wallet_reveal_links(card, base),
            }
        )
        return _public_headers(response)


@never_cache
@require_GET
def public_vcard(request, token):
    card = _resolve_card(token)
    if card is None:
        raise Http404
    with tenant_context(card.tenant):
        if not card.card_is_live:
            raise Http404
        signed = request.GET.get("t", "")
        if not verify_reveal_token(card, "vcard", signed):
            response = HttpResponse(
                "This download link has expired. Reveal the contact details again.",
                status=403,
                content_type="text/plain; charset=utf-8",
            )
            return _public_headers(response)
        _event(card, "download", request, "vcard")
        payload = build_vcard(card, public_base_url(request))
        filename = (card.resolved_display_name or "contact").replace('"', "").replace("/", "-")
        response = HttpResponse(payload, content_type="text/vcard; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}.vcf"'
        return _public_headers(response)


@never_cache
@require_GET
def public_qr(request, token):
    card = _resolve_card(token)
    if card is None:
        raise Http404
    with tenant_context(card.tenant):
        if not card.card_is_live:
            raise Http404
        try:
            svg = segno.make(qr_url(card, public_base_url(request)), error="m").svg_inline(
                scale=5, border=2, dark="#0f172a"
            )
        except Exception:
            logger.exception("Could not build a rotating QR code")
            raise Http404
        response = HttpResponse(svg, content_type="image/svg+xml; charset=utf-8")
        response["Cache-Control"] = "no-store, max-age=0"
        response["X-Robots-Tag"] = "noindex, nofollow"
        return response


@require_GET
def banner_click(request, pk: int):
    token = request.GET.get("t", "")
    payload = banner_click_url_valid(token)
    if not payload or payload.get("banner") != pk:
        return HttpResponseRedirect("/")
    card = _resolve_card(str(payload.get("assignment") or ""))
    if card is None:
        return HttpResponseRedirect("/")
    with tenant_context(card.tenant):
        banner = SignatureBanner.objects.filter(pk=pk).first()
        if banner is None or not card.card_is_live:
            return HttpResponseRedirect("/")
        fallback = absolute_url(card.public_path, public_base_url(request))
        target = banner.link_url
        parsed = urlparse(target or "")
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            target = fallback
        if not banner.link_url:
            return HttpResponseRedirect(fallback)
        SignatureBanner.objects.filter(pk=banner.pk).update(
            click_count=F("click_count") + 1
        )
        _event(card, "banner", request, banner.name)
    response = HttpResponseRedirect(target)
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response


@require_GET
def signature_asset(request, token):
    asset = (
        SignatureAsset.objects.all_tenants().filter(public_token=token).first()
    )
    if asset is None:
        raise Http404
    if media_path_tenant(asset.file_path) != asset.tenant_id:
        raise Http404
    media_root = os.path.realpath(str(settings.MEDIA_ROOT))
    tenant_root = os.path.realpath(
        os.path.join(media_root, "tenants", str(asset.tenant_id))
    )
    try:
        # Resolve traversal and symlinks before serving so a crafted path can
        # never escape this workspace's media folder.
        full_path = os.path.realpath(safe_join(media_root, asset.file_path))
        if os.path.commonpath([tenant_root, full_path]) != tenant_root:
            raise Http404
    except (SuspiciousFileOperation, ValueError):
        raise Http404
    if not os.path.isfile(full_path):
        raise Http404
    content_type = mimetypes.guess_type(full_path)[0] or ""
    if not content_type.startswith("image/"):
        raise Http404
    response = FileResponse(
        open(full_path, "rb"),
        content_type=content_type,
    )
    filename = os.path.basename(full_path).replace('"', "")
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    response["Cache-Control"] = "public, max-age=31536000, immutable"
    response["Cross-Origin-Resource-Policy"] = "cross-origin"
    response["X-Content-Type-Options"] = "nosniff"
    return response


# ---------------------------------------------------------------------------
# Wallet downloads
# ---------------------------------------------------------------------------
def _resolve_wallet_pass(serial: str, platform: str) -> WalletPass | None:
    return (
        WalletPass.objects.all_tenants()
        .select_related("assignment__employee", "assignment__tenant", "design")
        .filter(serial=serial, platform=platform)
        .first()
    )


def _wallet_unavailable(message: str = "This wallet pass is not available.") -> HttpResponse:
    response = HttpResponse(message, status=503, content_type="text/plain; charset=utf-8")
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@never_cache
@require_GET
def wallet_apple_download(request, serial):
    pass_record = _resolve_wallet_pass(serial, "apple")
    if pass_record is None:
        raise Http404
    with tenant_context(pass_record.assignment.tenant):
        card = pass_record.assignment
        if not card.card_is_live:
            raise Http404
        if not verify_reveal_token(card, "wallet:apple", request.GET.get("t", "")):
            raise Http404
        if not apple_configured():
            return _wallet_unavailable("Apple Wallet is not configured for this workspace.")
        try:
            pass_record = ensure_wallet_pass(card, "apple")
            content, filename = build_apple_pass(
                pass_record, base_url=public_base_url(request)
            )
        except WalletError as exc:
            logger.warning("Apple Wallet pass could not be built: %s", exc)
            return _wallet_unavailable("This Apple Wallet pass could not be generated.")
        except Exception:
            logger.exception("Unexpected failure while building an Apple Wallet pass")
            return _wallet_unavailable("This Apple Wallet pass could not be generated.")
        WalletPass.objects.filter(pk=pass_record.pk).update(
            download_count=pass_record.download_count + 1
        )
        _event(card, "wallet", request, "apple")
    response = HttpResponse(content, content_type="application/vnd.apple.pkpass")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@never_cache
@require_GET
def wallet_google_download(request, serial):
    pass_record = _resolve_wallet_pass(serial, "google")
    if pass_record is None:
        raise Http404
    with tenant_context(pass_record.assignment.tenant):
        card = pass_record.assignment
        if not card.card_is_live:
            raise Http404
        if not verify_reveal_token(card, "wallet:google", request.GET.get("t", "")):
            raise Http404
        if not google_configured():
            return _wallet_unavailable("Google Wallet is not configured for this workspace.")
        try:
            pass_record = ensure_wallet_pass(card, "google")
            url = build_google_save_url(pass_record, base_url=public_base_url(request))
        except WalletError as exc:
            logger.warning("Google Wallet pass could not be built: %s", exc)
            return _wallet_unavailable("This Google Wallet pass could not be generated.")
        except Exception:
            logger.exception("Unexpected failure while building a Google Wallet link")
            return _wallet_unavailable("This Google Wallet pass could not be generated.")
        WalletPass.objects.filter(pk=pass_record.pk).update(
            download_count=pass_record.download_count + 1
        )
        _event(card, "wallet", request, "google")
    response = HttpResponseRedirect(url)
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


# ---------------------------------------------------------------------------
# Apple Wallet web service
# ---------------------------------------------------------------------------
def _apple_header_authorised(request, pass_record: WalletPass) -> bool:
    header = request.headers.get("Authorization", "")
    if not header.startswith("ApplePass "):
        return False
    supplied = header[len("ApplePass ") :].strip()
    expected = pass_record.auth_token_plain
    return bool(supplied and expected and hmac.compare_digest(supplied, expected))


def _apple_pass_type_id() -> str:
    return (get_company_settings().get("apple_wallet_pass_type_id") or "").strip()


@csrf_exempt
@require_POST
def apple_register(request, device_id, pass_type_id, serial):
    pass_record = _resolve_wallet_pass(serial, "apple")
    if pass_record is None:
        raise Http404
    with tenant_context(pass_record.assignment.tenant):
        if pass_type_id != _apple_pass_type_id():
            raise Http404
        if not _apple_header_authorised(request, pass_record):
            return HttpResponse(status=401)
        if pass_record.status != "active":
            return HttpResponse(status=404)
        try:
            payload = json.loads(request.body[:32_768].decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return HttpResponse(status=400)
        push_token = str(payload.get("pushToken") or "").strip()[:255] if isinstance(payload, dict) else ""
        if not push_token:
            return HttpResponse(status=400)
        encrypted_token = encrypt_secret(push_token)
        device_id = (device_id or "").strip()[:255]
        if not device_id:
            return HttpResponse(status=400)
        _, created = WalletDeviceRegistration.objects.get_or_create(
            pass_record=pass_record,
            device_library_identifier=device_id,
            defaults={"push_token": encrypted_token},
        )
        if not created:
            WalletDeviceRegistration.objects.filter(
                pass_record=pass_record, device_library_identifier=device_id
            ).update(push_token=encrypted_token, updated_at=timezone.now())
        response = HttpResponse(status=201 if created else 200)
        response["Cache-Control"] = "no-store"
        return response


@csrf_exempt
@require_http_methods(["DELETE"])
def apple_unregister(request, device_id, pass_type_id, serial):
    pass_record = _resolve_wallet_pass(serial, "apple")
    if pass_record is None:
        raise Http404
    with tenant_context(pass_record.assignment.tenant):
        if pass_type_id != _apple_pass_type_id():
            raise Http404
        if not _apple_header_authorised(request, pass_record):
            return HttpResponse(status=401)
        WalletDeviceRegistration.objects.filter(
            pass_record=pass_record, device_library_identifier=(device_id or "")[:255]
        ).delete()
    response = HttpResponse(status=200)
    response["Cache-Control"] = "no-store"
    return response


@never_cache
@require_GET
def apple_serials(request, device_id, pass_type_id):
    record = (
        WalletPass.objects.all_tenants()
        .select_related("assignment__tenant")
        .filter(platform="apple")
        .filter(device_registrations__device_library_identifier=(device_id or "")[:255])
        .first()
    )
    if record is None:
        return HttpResponse(status=204)
    with tenant_context(record.assignment.tenant):
        if pass_type_id != _apple_pass_type_id():
            raise Http404
        if not _apple_header_authorised(request, record):
            return HttpResponse(status=401)
        try:
            since = int(request.GET.get("passesUpdatedSince") or 0)
        except (TypeError, ValueError):
            since = 0
        rows = [
            row
            for row in WalletPass.objects.filter(
                platform="apple",
                device_registrations__device_library_identifier=(device_id or "")[:255],
            ).order_by("id")
            if row.update_tag > since
        ]
        if not rows:
            return HttpResponse(status=204)
        last_updated = max(row.update_tag for row in rows)
        response = JsonResponse(
            {
                "serialNumbers": [row.serial for row in rows],
                "lastUpdated": str(last_updated),
            }
        )
        response["Cache-Control"] = "no-store"
        return response


@csrf_exempt
@require_http_methods(["POST", "DELETE"])
def apple_registration(request, device_id, pass_type_id, serial):
    if request.method == "DELETE":
        return apple_unregister(request, device_id, pass_type_id, serial)
    return apple_register(request, device_id, pass_type_id, serial)


@never_cache
@require_GET
def apple_latest_pass(request, pass_type_id, serial):
    pass_record = _resolve_wallet_pass(serial, "apple")
    if pass_record is None:
        raise Http404
    with tenant_context(pass_record.assignment.tenant):
        if pass_type_id != _apple_pass_type_id():
            raise Http404
        if not _apple_header_authorised(request, pass_record):
            return HttpResponse(status=401)
        if not apple_configured():
            return HttpResponse(status=503)
        try:
            content, _filename = build_apple_pass(
                pass_record, base_url=public_base_url(request)
            )
        except Exception:
            logger.exception("Could not rebuild an Apple Wallet pass for the web service")
            return HttpResponse(status=503)
    response = HttpResponse(content, content_type="application/vnd.apple.pkpass")
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
