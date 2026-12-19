"""Smoke test: signatures, public cards, anti-scraping, wallet passes and delivery.

Everything runs inside one rolled-back transaction with an isolated MEDIA_ROOT
so the seeded workspace is never touched by the temporary tenants and uploads.
"""

import json
import os
import re
import shutil
import sys
import tempfile
import uuid
from datetime import date, timedelta
from io import BytesIO
from urllib.parse import parse_qs, urlparse

import django

from scripts.smoke_guard import require_smoke_context, runtime_password

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
tenant, email, password = require_smoke_context()

from django.contrib.auth.hashers import make_password
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.signing import SignatureExpired
from django.db import transaction
from django.test import Client as TestClient
from django.test import override_settings
from django.utils import timezone
from PIL import Image

from apps.core.crypto import decrypt_secret
from apps.core.models import AuditLog, Employee, ModuleAccessGrant, User
from apps.core.services import get_company_settings
from apps.core.tenancy import tenant_context
from apps.saas.models import SaasModule, TenantMembership
from apps.saas.services import licence_manifest, provision_tenant, toggle_tenant_module
from apps.signatures import public_views, services
from apps.signatures.models import (
    EmployeeSignature,
    PublicCardEvent,
    SignatureAsset,
    SignatureBanner,
    SignatureDeployment,
    SignatureIntegration,
    SignatureSyncTask,
    SignatureTemplate,
    WalletDesign,
    WalletDeviceRegistration,
    WalletPass,
)
from apps.signatures.services import (
    qr_token,
    queue_sync,
    render_signature,
    reveal_token,
    verify_qr_token,
)
from apps.signatures.wallet import ensure_wallet_pass

failures = []
stamp = uuid.uuid4().hex[:10]
BASE = "http://localhost"


def check(label, condition, detail=""):
    if condition:
        print(f"PASS {label}")
    else:
        failures.append(label)
        print(f"FAIL {label} {detail}")


def make_png(color="#334155", size=(96, 96)):
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def make_employee(code, first, last, email, job_title, owner_id):
    return Employee.objects.create(
        employee_code=code,
        first_name=first,
        last_name=last,
        email=email,
        phone="+254700000100",
        job_title=job_title,
        hire_date=date.today(),
        status="active",
        employment_status="active",
        created_by=owner_id,
        created_at=timezone.now(),
    )


def strict_post(client, path, data):
    token = client.cookies.get("csrftoken")
    payload = dict(data)
    payload["csrfmiddlewaretoken"] = token.value if token else ""
    return client.post(path, payload)


class Rollback(Exception):
    pass


TEMPLATE_HTML = """
<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="font-family:{{ font_family }}; color:{{ ink_color }};">
  <tr>
    <td>
      <div style="font-size:16px; font-weight:700;">{{ full_name }}</div>
      <div style="font-size:12px; color:{{ accent_color }};">{{ job_title }}</div>
      <div><a href="mailto:{{ email }}">{{ email }}</a> &middot; {{ phone }}</div>
      {% if public_card_url %}<div><a href="{{ public_card_url }}">Digital card</a></div>{% endif %}
      {% if banner_html %}<div>{{ banner_html|safe }}</div>{% endif %}
      <script>alert('xss')</script>
      <img src="https://example.com/tracker.png" onerror="alert('xss')">
      <iframe src="https://evil.example/"></iframe>
      <a id="badlink" href="javascript:alert('xss')">Click</a>
    </td>
  </tr>
</table>
"""

tmp_media = tempfile.mkdtemp(prefix="sora-signatures-smoke-")

try:
    with override_settings(MEDIA_ROOT=tmp_media):
        with transaction.atomic():
            owner_a_password = runtime_password()
            owner_b_password = runtime_password()
            outcome_a = provision_tenant(
                company_name=f"Smoke Signatures A {stamp}",
                admin_email=f"sig.a.{stamp}@example.com",
                password=owner_a_password,
                first_name="Ada",
                last_name="Admin",
                module_codes=["SORA_SIGNATURES"],
                trial_days=30,
            )
            tenant_a, owner_a = outcome_a["tenant"], outcome_a["user"]
            outcome_b = provision_tenant(
                company_name=f"Smoke Signatures B {stamp}",
                admin_email=f"sig.b.{stamp}@example.com",
                password=owner_b_password,
                first_name="Bola",
                last_name="Admin",
                module_codes=["SORA_SIGNATURES"],
                trial_days=30,
            )
            tenant_b, owner_b = outcome_b["tenant"], outcome_b["user"]

            client_a = TestClient(headers={"host": "localhost"})
            client_b = TestClient(headers={"host": "localhost"})
            assert client_a.login(email=owner_a.email, password=owner_a_password)
            assert client_b.login(email=owner_b.email, password=owner_b_password)

            # ----------------------------------------------------------
            # Workspace pages, starter content and UI
            # ----------------------------------------------------------
            response = client_a.get("/signatures/")
            page = response.content.decode("utf-8", "replace")
            check("dashboard_ok", response.status_code == 200, response.status_code)
            check("dashboard_brand", "Signatures" in page or "Digital cards" in page)
            check("nav_signatures_menu", "Signatures &amp; Cards" in page or "Signatures & Cards" in page)
            check("nav_manage_items_for_admin", "/signatures/integrations" in page and "/signatures/settings" in page)
            with tenant_context(tenant_a):
                check("starter_templates", SignatureTemplate.objects.count() == 3, SignatureTemplate.objects.count())
                check("starter_integrations", SignatureIntegration.objects.count() == 2)
                check("starter_wallet_designs", WalletDesign.objects.count() == 2, WalletDesign.objects.count())

            client_b.get("/signatures/")

            for path in (
                "/signatures/templates",
                "/signatures/templates/new",
                "/signatures/banners",
                "/signatures/banners/new",
                "/signatures/employees",
                "/signatures/employees/new",
                "/signatures/employees/bulk",
                "/signatures/deployments",
                "/signatures/queue",
                "/signatures/integrations",
                "/signatures/integrations/google",
                "/signatures/integrations/microsoft",
                "/signatures/wallet",
                "/signatures/wallet/new",
                "/signatures/settings",
            ):
                response = client_a.get(path)
                check(f"page{path}", response.status_code == 200, response.status_code)

            with tenant_context(tenant_a):
                default_template = SignatureTemplate.objects.get(is_default=True)
                client_a.get("/signatures/")

            # ----------------------------------------------------------
            # Employees (tenant A and tenant B)
            # ----------------------------------------------------------
            with tenant_context(tenant_a):
                employee_a1 = make_employee(
                    f"A1-{stamp}", "Ada", "Lovelace", f"ada.{stamp}@example.com", "Chief Engineer", owner_a.pk
                )
                employee_a2 = make_employee(
                    f"A2-{stamp}", "Grace", "Hopper", f"grace.{stamp}@example.com", "Operations Lead", owner_a.pk
                )
                employee_a3 = make_employee(
                    f"A3-{stamp}", "Katherine", "Johnson", f"katherine.{stamp}@example.com", "Analyst", owner_a.pk
                )
            with tenant_context(tenant_b):
                employee_b1 = make_employee(
                    f"B1-{stamp}", "Bola", "Adeyemi", f"bola.{stamp}@example.com", "Partner", owner_b.pk
                )
                b_template = SignatureTemplate.objects.get(is_default=True)
                assignment_b = EmployeeSignature.objects.create(
                    employee=employee_b1,
                    template=b_template,
                    display_name="Bola Adeyemi",
                    job_title="Partner",
                    public_enabled=True,
                    reveal_mode="tap",
                    signature_status="active",
                )
                queue_sync(assignment_b, trigger="manual", reason="Smoke tenant B task")

            # ----------------------------------------------------------
            # Public settings and wallet credentials
            # ----------------------------------------------------------
            response = client_a.post(
                "/signatures/settings",
                {
                    "form_name": "public",
                    "signature_public_base_url": BASE,
                    "turnstile_site_key": "1x00000000000000000000AA",
                    "turnstile_secret_key": "1x0000000000000000000000000000000AA",
                    "signature_disclaimer": "Smoke test disclaimer for legal footer.",
                },
            )
            check("public_settings_saved", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                values = get_company_settings()
                check("public_base_stored", values.get("signature_public_base_url") == BASE)
                check(
                    "turnstile_secret_encrypted",
                    values.get("turnstile_secret_key", "").startswith("enc:v1:"),
                    values.get("turnstile_secret_key", "")[:12],
                )
                check(
                    "turnstile_secret_roundtrip",
                    decrypt_secret(values.get("turnstile_secret_key", ""))
                    == "1x0000000000000000000000000000000AA",
                )
            response = client_a.post(
                "/signatures/settings",
                {
                    "form_name": "apple",
                    "apple_wallet_team_id": "TEAM123456",
                    "apple_wallet_pass_type_id": "pass.com.sora.smoke",
                },
            )
            check("apple_settings_saved", response.status_code == 302, response.status_code)
            response = client_a.post(
                "/signatures/settings",
                {
                    "form_name": "google",
                    "google_wallet_issuer_id": "3388000000022300000",
                    "google_wallet_service_email": "wallet@example.iam.gserviceaccount.com",
                    "google_wallet_class_suffix": "sora_smoke",
                },
            )
            check("google_settings_saved", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                values = get_company_settings()
                check("apple_pass_type_stored", values.get("apple_wallet_pass_type_id") == "pass.com.sora.smoke")
                check("google_issuer_stored", values.get("google_wallet_issuer_id") == "3388000000022300000")

            # ----------------------------------------------------------
            # Campaign banner and template versioning / sanitising
            # ----------------------------------------------------------
            response = client_a.post(
                "/signatures/banners/new",
                {
                    "name": "Smoke campaign",
                    "campaign": "Launch",
                    "alt_text": "Smoke campaign banner",
                    "link_url": "https://example.com/campaign",
                    "starts_at": "",
                    "ends_at": "",
                    "weight": "10",
                    "status": "active",
                    "image_upload": SimpleUploadedFile(
                        "banner.png", make_png("#0EA5E9", (520, 120)), content_type="image/png"
                    ),
                },
            )
            check("banner_created", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                banner = SignatureBanner.objects.filter(name="Smoke campaign").first()
                check("banner_persisted", banner is not None)
                check("banner_image_asset", bool(banner and banner.image and banner.image.file_path))

            template_payload = {
                "name": default_template.name,
                "description": "Smoke updated layout",
                "layout": "modern",
                "status": "active",
                "accent_color": "#FFD700",
                "ink_color": "#111827",
                "background_color": "#FFFFFF",
                "font_family": "Arial, sans-serif",
                "html_template": TEMPLATE_HTML,
                "text_template": "{{ full_name }}\n{{ job_title }}\n{{ email }}",
                "default_banner": str(banner.pk),
                "is_default": "on",
            }
            response = client_a.post(
                f"/signatures/templates/{default_template.pk}",
                template_payload,
            )
            check("template_updated", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                default_template.refresh_from_db()
                check("template_version_two", default_template.version == 2, default_template.version)
                check("template_default_banner", default_template.default_banner_id == banner.pk)

            # ----------------------------------------------------------
            # Employee signature with avatar upload
            # ----------------------------------------------------------
            response = client_a.post(
                "/signatures/employees/new",
                {
                    "employee": str(employee_a1.pk),
                    "template": str(default_template.pk),
                    "banner": str(banner.pk),
                    "display_name": "Ada Signature",
                    "job_title": "Chief Test Officer",
                    "email": f"ada.signature.{stamp}@example.com",
                    "phone": "+254711000111",
                    "website": "https://example.com/ada",
                    "calendar_url": "https://cal.example.com/ada",
                    "pronouns": "she/her",
                    "tagline": "Smoke test card",
                    "public_enabled": "on",
                    "reveal_mode": "tap",
                    "card_headline": "Testing signatures",
                    "card_bio": "A public digital business card used by the smoke test.",
                    "card_accent": "#112233",
                    "card_background": "#0A0B0C",
                    "card_text": "#F0F0F0",
                    "signature_status": "active",
                    "avatar_upload": SimpleUploadedFile(
                        "avatar.png", make_png("#1D4ED8", (160, 160)), content_type="image/png"
                    ),
                },
            )
            check("assignment_created", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                assignment_a1 = (
                    EmployeeSignature.objects.select_related("employee", "template", "banner", "avatar")
                    .filter(employee=employee_a1)
                    .first()
                )
                check("assignment_persisted", assignment_a1 is not None)
                check("assignment_active", assignment_a1 and assignment_a1.signature_status == "active")
                check("assignment_avatar", bool(assignment_a1 and assignment_a1.avatar))
                a1_email = assignment_a1.resolved_email if assignment_a1 else ""
                a1_phone = assignment_a1.resolved_phone if assignment_a1 else ""
                avatar_token = (
                    assignment_a1.avatar.public_token if assignment_a1 and assignment_a1.avatar else ""
                )
                task_a1 = (
                    SignatureSyncTask.objects.filter(assignment=assignment_a1, status="pending").first()
                    if assignment_a1
                    else None
                )
                check("assignment_queued", task_a1 is not None, task_a1.trigger if task_a1 else "")
                check("assignment_trigger", task_a1 and task_a1.trigger == "manual", task_a1.trigger if task_a1 else "")
                check(
                    "assignment_overrides",
                    assignment_a1 and assignment_a1.resolved_email.startswith("ada.signature.")
                    and assignment_a1.resolved_phone == "+254711000111",
                )

            response = client_a.get(f"/signatures/employees/{assignment_a1.pk}")
            check("assignment_detail_ok", response.status_code == 200, response.status_code)

            # Editing the shared template after a live signature exists must queue it.
            template_payload["description"] = "Smoke updated layout, second pass"
            response = client_a.post(
                f"/signatures/templates/{default_template.pk}",
                template_payload,
            )
            check("template_reedited", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                default_template.refresh_from_db()
                assignment_a1.refresh_from_db()
                check("template_version_three", default_template.version == 3, default_template.version)
                task_a1 = assignment_a1.sync_tasks.filter(status="pending").first()
                check("template_queued_assignment", task_a1 is not None and task_a1.trigger == "template",
                      task_a1.trigger if task_a1 else "")

            # HR changes flow into the delivery queue and refresh wallet passes.
            with tenant_context(tenant_a):
                employee_a1.phone = "+254722000222"
                employee_a1.save(update_fields=["phone", "updated_at"])
                assignment_a1.refresh_from_db()
                task_a1 = assignment_a1.sync_tasks.filter(status="pending").first()
                check("hr_change_queued", task_a1 is not None and task_a1.trigger == "hr_change",
                      task_a1.trigger if task_a1 else "")
                check("hr_change_reason", task_a1 is not None and "phone" in (task_a1.reason or ""))

            # ----------------------------------------------------------
            # Rendered signature sanitising and banner plumbing
            # ----------------------------------------------------------
            with tenant_context(tenant_a):
                rendered = render_signature(assignment_a1, base_url=BASE)
                html = rendered.html
                check("render_hash", len(rendered.content_hash) == 64, len(rendered.content_hash))
                check("render_template_version", rendered.template_version == 3, rendered.template_version)
                check("render_banner_selected", rendered.banner is not None, rendered.banner)
                check("sanitizer_removes_script", "<script" not in html.lower())
                check("sanitizer_removes_iframe", "<iframe" not in html.lower())
                check("sanitizer_removes_handler", "onerror" not in html.lower())
                check("sanitizer_removes_javascript_url", "javascript:" not in html.lower())
                check("render_contact", "ada.signature." in html and "+254711000111" in html)
                check("render_public_link", f"/p/{assignment_a1.public_token}" in html)
                click_match = re.search(rf"/s/b/{banner.pk}\?t=[^\s\"&<]+", html)
                check("render_banner_click_link", click_match is not None, click_match.group(0) if click_match else "")

            # ----------------------------------------------------------
            # Bulk assignment for two more people
            # ----------------------------------------------------------
            response = client_a.post(
                "/signatures/employees/bulk",
                {
                    "employees": [str(employee_a2.pk), str(employee_a3.pk)],
                    "template": str(default_template.pk),
                    "banner": str(banner.pk),
                    "activate": "on",
                    "create_cards": "on",
                },
            )
            check("bulk_assign", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                assignment_a2 = EmployeeSignature.objects.get(employee=employee_a2)
                assignment_a3 = EmployeeSignature.objects.get(employee=employee_a3)
                check("bulk_created", assignment_a2.signature_status == "active" and assignment_a3.signature_status == "active")
                check("bulk_public", assignment_a2.public_enabled and assignment_a3.public_enabled)
                check("bulk_queued", SignatureSyncTask.objects.filter(
                    assignment__in=[assignment_a2, assignment_a3], status="pending"
                ).count() == 2)

            # A3 uses the human check instead of plain tap-to-reveal.
            response = client_a.post(
                f"/signatures/employees/{assignment_a3.pk}/edit",
                {
                    "employee": str(employee_a3.pk),
                    "template": str(default_template.pk),
                    "banner": str(banner.pk),
                    "display_name": "Katherine Johnson",
                    "job_title": "Analyst",
                    "email": f"katherine.{stamp}@example.com",
                    "phone": "+254733000333",
                    "website": "",
                    "calendar_url": "",
                    "pronouns": "",
                    "tagline": "Human-checked card",
                    "public_enabled": "on",
                    "reveal_mode": "tap_turnstile",
                    "card_headline": "Turnstile card",
                    "card_bio": "This card requires a verified visitor before revealing contact details.",
                    "card_accent": "#0F766E",
                    "card_background": "#052E2B",
                    "card_text": "#ECFDF5",
                    "signature_status": "active",
                },
            )
            check("assignment_a3_turnstile", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                assignment_a3.refresh_from_db()
                check("assignment_a3_mode", assignment_a3.reveal_mode == "tap_turnstile")

            # ----------------------------------------------------------
            # Public card: headers, no contact data, QR and asset safety
            # ----------------------------------------------------------
            token_a1 = assignment_a1.public_token
            qr_value = qr_token(assignment_a1)
            response = client_a.get(f"/p/{token_a1}?k={qr_value}")
            public_html = response.content.decode("utf-8", "replace")
            check("public_card_ok", response.status_code == 200, response.status_code)
            cache_control = response.headers.get("Cache-Control", "")
            check("public_no_cache",
                  "no-store" in cache_control and "no-cache" in cache_control and "max-age=0" in cache_control,
                  cache_control)
            check("public_noindex", "noindex" in response.headers.get("X-Robots-Tag", ""))
            check("public_referrer", response.headers.get("Referrer-Policy") == "no-referrer")
            check("public_csp", response.headers.get("Content-Security-Policy") == public_views.PUBLIC_CSP)
            check("public_hides_email", a1_email not in public_html)
            check("public_hides_phone", a1_phone not in public_html)
            check("public_hides_vcard", "BEGIN:VCARD" not in public_html)
            check("public_shows_name", "Ada Signature" in public_html)
            with tenant_context(tenant_a):
                check(
                    "public_qr_view_event",
                    PublicCardEvent.objects.filter(assignment=assignment_a1, event="view", detail="qr").exists(),
                )

            response = client_a.get(f"/p/{token_a1}?k=not-a-token")
            check("public_bad_qr_page", response.status_code == 200, response.status_code)
            with tenant_context(tenant_a):
                check(
                    "public_stale_qr_event",
                    PublicCardEvent.objects.filter(assignment=assignment_a1, event="stale_qr").exists(),
                )

            response = client_a.get(f"/p/{token_a1}/qr.svg")
            check("public_qr_svg", response.status_code == 200 and "<svg" in response.content.decode("utf-8", "replace"),
                  response.status_code)

            fresh = verify_qr_token(assignment_a1, qr_token(assignment_a1, at=timezone.localdate()))
            yesterday = verify_qr_token(
                assignment_a1, qr_token(assignment_a1, at=timezone.localdate() - timedelta(days=1))
            )
            old = verify_qr_token(
                assignment_a1, qr_token(assignment_a1, at=timezone.localdate() - timedelta(days=3))
            )
            foreign = verify_qr_token(assignment_a1, qr_token(assignment_a3))
            check("qr_fresh_token", fresh == (True, True), fresh)
            check("qr_yesterday_token", yesterday == (True, True), yesterday)
            check("qr_old_but_valid", old == (True, False), old)
            check("qr_foreign_rejected", foreign == (False, False), foreign)

            original_loads = services.loads
            try:
                def expired(*args, **kwargs):
                    raise SignatureExpired()
                services.loads = expired
                check("qr_expired_token", verify_qr_token(assignment_a1, qr_value) == (False, False))
            finally:
                services.loads = original_loads

            avatar = avatar_token
            response = client_a.get(f"/signature-assets/{avatar}")
            check("asset_served", response.status_code == 200, response.status_code)
            check("asset_type", response.headers.get("Content-Type", "").startswith("image/png"),
                  response.headers.get("Content-Type"))
            check("asset_immutable", "immutable" in response.headers.get("Cache-Control", ""))

            with tenant_context(tenant_a):
                foreign_asset = SignatureAsset.objects.create(
                    kind="avatar",
                    file_path=f"tenants/{tenant_b.pk}/signatures/foreign.png",
                    original_name="foreign.png",
                )
                traversal_asset = SignatureAsset.objects.create(
                    kind="avatar",
                    file_path="../outside.png",
                    original_name="outside.png",
                )
                text_path = f"tenants/{tenant_a.pk}/signatures/notes.txt"
                text_full = os.path.join(tmp_media, *text_path.split("/"))
                os.makedirs(os.path.dirname(text_full), exist_ok=True)
                with open(text_full, "wb") as handle:
                    handle.write(b"not an image")
                text_asset = SignatureAsset.objects.create(
                    kind="avatar", file_path=text_path, original_name="notes.txt"
                )
            check("asset_cross_tenant_blocked",
                  client_a.get(f"/signature-assets/{foreign_asset.public_token}").status_code == 404)
            check("asset_traversal_blocked",
                  client_a.get(f"/signature-assets/{traversal_asset.public_token}").status_code == 404)
            check("asset_non_image_blocked",
                  client_a.get(f"/signature-assets/{text_asset.public_token}").status_code == 404)

            # ----------------------------------------------------------
            # Reveal flow: CSRF, honeypot, cross-origin, vCard
            # ----------------------------------------------------------
            strict = TestClient(enforce_csrf_checks=True, headers={"host": "localhost"})
            strict.get(f"/p/{token_a1}")
            response = strict.post(f"/p/{token_a1}/reveal", {"company_website": ""})
            check("reveal_csrf_required", response.status_code == 403, response.status_code)
            response = strict_post(strict, f"/p/{token_a1}/reveal", {"company_website": ""})
            payload = json.loads(response.content.decode("utf-8"))
            check("reveal_ok", response.status_code == 200 and payload.get("ok"), payload)
            check("reveal_email", payload.get("contact", {}).get("email") == a1_email, payload.get("contact"))
            check("reveal_phone", payload.get("contact", {}).get("phone") == a1_phone, payload.get("contact"))
            check("reveal_wallet_empty", payload.get("wallet") == {}, payload.get("wallet"))
            check("reveal_vcard_url", "/vcard?t=" in payload.get("vcard_url", ""), payload.get("vcard_url"))

            response = strict_post(
                strict, f"/p/{token_a1}/reveal", {"company_website": "https://spam.example"}
            )
            check("reveal_honeypot", response.status_code == 400, response.status_code)
            check("reveal_honeypot_json", json.loads(response.content.decode("utf-8")).get("error") == "verification_failed")

            response = client_a.post(
                f"/p/{token_a1}/reveal",
                {"company_website": ""},
                headers={"Origin": "https://evil.example"},
            )
            check("reveal_cross_origin", response.status_code == 403, response.status_code)
            with tenant_context(tenant_a):
                check(
                    "reveal_bot_events",
                    PublicCardEvent.objects.filter(assignment=assignment_a1, event="bot_blocked").count() >= 2,
                )

            vcard_parts = urlparse(payload["vcard_url"])
            response = client_a.get(vcard_parts.path + "?" + vcard_parts.query)
            vcard = response.content.decode("utf-8", "replace")
            check("vcard_ok", response.status_code == 200, response.status_code)
            check("vcard_content", "BEGIN:VCARD" in vcard and "VERSION:3.0" in vcard)
            check("vcard_phone", "+254711000111" in vcard)
            check("vcard_disposition", "attachment" in response.headers.get("Content-Disposition", ""))
            with tenant_context(tenant_a):
                check(
                    "vcard_event",
                    PublicCardEvent.objects.filter(assignment=assignment_a1, event="download").exists(),
                )

            try:
                def expired_reveal(*args, **kwargs):
                    raise SignatureExpired()
                services.loads = expired_reveal
                response = client_a.get(vcard_parts.path + "?" + vcard_parts.query)
                check("vcard_expired", response.status_code == 403, response.status_code)
            finally:
                services.loads = original_loads

            # ----------------------------------------------------------
            # Signed banner click, counting and telemetry
            # ----------------------------------------------------------
            response = client_a.get(click_match.group(0))
            check("banner_click_redirects", response.status_code == 302, response.status_code)
            check("banner_click_target", response.headers.get("Location") == "https://example.com/campaign",
                  response.headers.get("Location"))
            with tenant_context(tenant_a):
                banner.refresh_from_db()
                check("banner_click_count", banner.click_count == 1, banner.click_count)
                check(
                    "banner_click_event",
                    PublicCardEvent.objects.filter(assignment=assignment_a1, event="banner").exists(),
                )
            check("banner_click_unsigned_rejected",
                  client_a.get(f"/s/b/{banner.pk}").headers.get("Location") == "/")

            # ----------------------------------------------------------
            # Wallet download gating and Apple web service
            # ----------------------------------------------------------
            with tenant_context(tenant_a):
                apple_pass = ensure_wallet_pass(assignment_a1, "apple")
                google_pass = ensure_wallet_pass(assignment_a1, "google")
                check("wallet_auth_token_encrypted",
                      apple_pass.auth_token.startswith("enc:v1:"), apple_pass.auth_token[:12])
                apple_token = reveal_token(assignment_a1, "wallet:apple")
                google_token = reveal_token(assignment_a1, "wallet:google")
                apple_plain = apple_pass.auth_token_plain
            check("wallet_apple_bad_token",
                  client_a.get(f"/wallet/apple/{apple_pass.serial}").status_code == 404)
            check("wallet_apple_unconfigured",
                  client_a.get(f"/wallet/apple/{apple_pass.serial}?t={apple_token}").status_code == 503)
            check("wallet_google_unconfigured",
                  client_a.get(f"/wallet/google/{google_pass.serial}?t={google_token}").status_code == 503)

            wallet_client = TestClient(headers={"host": "localhost"})
            register_url = (
                f"/wallet/apple/v1/devices/smoke-device-1/registrations/"
                f"pass.com.sora.smoke/{apple_pass.serial}"
            )
            response = wallet_client.post(
                register_url,
                data=json.dumps({"pushToken": "push-token-smoke"}),
                content_type="application/json",
            )
            check("apple_register_requires_auth", response.status_code == 401, response.status_code)
            response = wallet_client.post(
                register_url,
                data=json.dumps({"pushToken": "push-token-smoke"}),
                content_type="application/json",
                headers={"Authorization": f"ApplePass {apple_plain}"},
            )
            check("apple_register_ok", response.status_code == 201, response.status_code)
            with tenant_context(tenant_a):
                check(
                    "apple_device_stored",
                    WalletDeviceRegistration.objects.filter(
                        pass_record=apple_pass, device_library_identifier="smoke-device-1"
                    ).exists(),
                )
            bad_type_url = (
                f"/wallet/apple/v1/devices/smoke-device-1/registrations/"
                f"pass.com.sora.wrong/{apple_pass.serial}"
            )
            response = wallet_client.post(
                bad_type_url,
                data=json.dumps({"pushToken": "push-token-smoke"}),
                content_type="application/json",
                headers={"Authorization": f"ApplePass {apple_plain}"},
            )
            check("apple_wrong_pass_type", response.status_code == 404, response.status_code)
            serials_url = "/wallet/apple/v1/devices/smoke-device-1/registrations/pass.com.sora.smoke"
            response = wallet_client.get(serials_url, headers={"Authorization": f"ApplePass {apple_plain}"})
            serials = json.loads(response.content.decode("utf-8")) if response.status_code == 200 else {}
            check("apple_serials", response.status_code == 200 and apple_pass.serial in serials.get("serialNumbers", []),
                  serials)
            response = wallet_client.get(
                f"/wallet/apple/v1/passes/pass.com.sora.smoke/{apple_pass.serial}",
                headers={"Authorization": f"ApplePass {apple_plain}"},
            )
            check("apple_latest_unconfigured", response.status_code == 503, response.status_code)
            response = wallet_client.delete(register_url, headers={"Authorization": f"ApplePass {apple_plain}"})
            check("apple_unregister", response.status_code == 200, response.status_code)
            response = wallet_client.get(serials_url, headers={"Authorization": f"ApplePass {apple_plain}"})
            check("apple_serials_empty_after_delete", response.status_code == 204, response.status_code)

            # ----------------------------------------------------------
            # Turnstile gate and rate limiting
            # ----------------------------------------------------------
            token_a3 = assignment_a3.public_token
            card_a3 = client_a.get(f"/p/{token_a3}")
            page_a3 = card_a3.content.decode("utf-8", "replace")
            check("turnstile_card_ok", card_a3.status_code == 200, card_a3.status_code)
            check("turnstile_widget", "challenges.cloudflare.com" in page_a3)
            check("turnstile_site_key", "1x00000000000000000000AA" in page_a3)

            strict.get(f"/p/{token_a3}")
            response = strict_post(strict, f"/p/{token_a3}/reveal", {"company_website": ""})
            payload = json.loads(response.content.decode("utf-8"))
            check("turnstile_required", response.status_code == 400 and payload.get("error") == "verification_required",
                  payload)

            original_verify = public_views._verify_turnstile
            try:
                public_views._verify_turnstile = lambda *args, **kwargs: True
                successes = 0
                for index in range(6):
                    response = client_a.post(
                        f"/p/{token_a3}/reveal",
                        {"company_website": "", "cf-turnstile-response": f"token-{index}"},
                    )
                    if response.status_code == 200:
                        successes += 1
                check("turnstile_successes", successes == 6, successes)
                response = client_a.post(
                    f"/p/{token_a3}/reveal",
                    {"company_website": "", "cf-turnstile-response": "token-final"},
                )
                check("reveal_rate_limited", response.status_code == 429, response.status_code)
                check("reveal_retry_after", response.headers.get("Retry-After") == "600",
                      response.headers.get("Retry-After"))
                with tenant_context(tenant_a):
                    check(
                        "reveal_rate_events",
                        PublicCardEvent.objects.filter(assignment=assignment_a3, event="reveal").count() == 6,
                    )
                    check(
                        "reveal_blocked_event",
                        PublicCardEvent.objects.filter(assignment=assignment_a3, event="blocked").exists(),
                    )
            finally:
                public_views._verify_turnstile = original_verify

            # ----------------------------------------------------------
            # Termination disables the card and voids wallet passes
            # ----------------------------------------------------------
            with tenant_context(tenant_a):
                a2_pass = ensure_wallet_pass(assignment_a2, "apple")
                employee_a2.employment_status = "terminated"
                employee_a2.save(update_fields=["employment_status", "updated_at"])
                assignment_a2.refresh_from_db()
                a2_pass.refresh_from_db()
                check("termination_disables_signature", assignment_a2.signature_status == "disabled",
                      assignment_a2.signature_status)
                check("termination_hides_public", assignment_a2.public_enabled is False)
                check("termination_voids_wallet", a2_pass.status == "voided", a2_pass.status)
                check("termination_audit", AuditLog.objects.filter(
                    action="signatures.disable", record_id=assignment_a2.pk
                ).exists())
            check("terminated_public_404",
                  client_a.get(f"/p/{assignment_a2.public_token}").status_code == 404)
            check("terminated_wallet_404",
                  client_a.get(
                      f"/wallet/apple/{a2_pass.serial}?t={reveal_token(assignment_a2, 'wallet:apple')}"
                  ).status_code == 404)

            # ----------------------------------------------------------
            # Manual deployment, queue processing and delivery records
            # ----------------------------------------------------------
            response = client_a.post(f"/signatures/employees/{assignment_a1.pk}/deploy", {})
            check("deploy_manual_redirect", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                deployment = SignatureDeployment.objects.filter(assignment=assignment_a1).first()
                check("deploy_manual_recorded", deployment is not None and deployment.status == "manual",
                      deployment.status if deployment else "")
                assignment_a1.refresh_from_db()
                check("deploy_manual_state", assignment_a1.sync_state == "manual", assignment_a1.sync_state)
                banner.refresh_from_db()
                check("deploy_counts_impression", banner.impression_count >= 1, banner.impression_count)
            response = client_a.post(f"/signatures/employees/{assignment_a1.pk}/manual", {})
            check("mark_manual_redirect", response.status_code == 302, response.status_code)

            with tenant_context(tenant_b):
                check(
                    "tenant_b_task_pending_before",
                    SignatureSyncTask.objects.filter(assignment=assignment_b, status="pending").exists(),
                )
            response = client_a.post("/signatures/queue/process", {"limit": "25"})
            check("queue_process_redirect", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                open_tasks = SignatureSyncTask.objects.exclude(status__in=["done", "skipped"]).count()
                check("queue_a_drained", open_tasks == 0, open_tasks)
                check("queue_a2_skipped",
                      SignatureSyncTask.objects.filter(assignment=assignment_a2, status="skipped").exists())
                check("queue_a1_done",
                      SignatureSyncTask.objects.filter(assignment=assignment_a1, status="done").exists())
                check("queue_a3_done",
                      SignatureSyncTask.objects.filter(assignment=assignment_a3, status="done").exists())
            with tenant_context(tenant_b):
                check(
                    "tenant_b_task_scoped",
                    SignatureSyncTask.objects.filter(assignment=assignment_b, status="pending").exists(),
                )

            response = client_a.get("/signatures/deployments")
            check("deployments_page", response.status_code == 200, response.status_code)
            response = client_a.get("/signatures/deployments.csv")
            csv_text = response.content.decode("utf-8", "replace")
            check("deployment_csv", response.status_code == 200 and csv_text.startswith("Time,"), csv_text[:80])
            check("deployment_csv_rows", "Ada Signature" in csv_text, csv_text[:200])

            with tenant_context(tenant_a):
                pending = queue_sync(assignment_a1, trigger="manual", reason="Smoke retry and skip")
                check("queue_retry_seeded", pending is not None)
            response = client_a.post(f"/signatures/queue/{pending.pk}/retry", {})
            check("queue_retry_redirect", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                pending.refresh_from_db()
                check("queue_retry_reset", pending.status == "pending" and pending.attempts == 0,
                      (pending.status, pending.attempts))
            response = client_a.post(f"/signatures/queue/{pending.pk}/skip", {})
            check("queue_skip_redirect", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                pending.refresh_from_db()
                check("queue_skip_state", pending.status == "skipped", pending.status)

            # ----------------------------------------------------------
            # Mailbox integrations: least privilege, secrets and OAuth state
            # ----------------------------------------------------------
            response = client_a.post(
                "/signatures/integrations/google",
                {
                    "display_name": "Google smoke mailbox",
                    "client_id": f"client-{stamp}.apps.googleusercontent.com",
                    "directory_id": "",
                    "scope": "openid email https://mail.google.com/",
                    "auto_deploy": "on",
                    "graph_signature_path": "",
                    "bridge_url": "",
                    "client_secret": "google-secret-value",
                    "bridge_secret": "",
                },
            )
            check("integration_scope_rejected", response.status_code == 200, response.status_code)
            check("integration_scope_error",
                  "least-privilege" in response.content.decode("utf-8", "replace"))

            response = client_a.post(
                "/signatures/integrations/google",
                {
                    "display_name": "Google smoke mailbox",
                    "client_id": f"client-{stamp}.apps.googleusercontent.com",
                    "directory_id": "",
                    "scope": "openid email https://www.googleapis.com/auth/gmail.settings.basic",
                    "auto_deploy": "on",
                    "graph_signature_path": "",
                    "bridge_url": "",
                    "client_secret": "google-secret-value",
                    "bridge_secret": "",
                },
            )
            check("integration_saved", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                google_integration = SignatureIntegration.objects.get(provider="google")
                check("integration_secret_encrypted",
                      google_integration.client_secret.startswith("enc:v1:") and
                      google_integration.client_secret_plain == "google-secret-value")
                check("integration_auto_deploy", google_integration.auto_deploy)
                check("integration_scope_stored",
                      google_integration.scope == "openid email https://www.googleapis.com/auth/gmail.settings.basic")
            response = client_a.post("/signatures/integrations/google/connect", {})
            check("integration_connect_redirect", response.status_code == 302, response.status_code)
            connect_url = response.headers.get("Location", "")
            check("integration_google_authorize",
                  connect_url.startswith("https://accounts.google.com/") and
                  "gmail.settings.basic" in connect_url and "access_type=offline" in connect_url,
                  connect_url[:160])
            state = client_a.session.get("signature_oauth_state", "")
            check("integration_state_stored", state.startswith("google:"), state[:20])
            response = client_a.get("/signatures/integrations/google/callback?state=wrong&code=abc")
            check("integration_state_mismatch", response.status_code == 302, response.status_code)
            check("integration_state_mismatch_target",
                  response.headers.get("Location") == "/signatures/integrations",
                  response.headers.get("Location"))

            client_a.post("/signatures/integrations/google/connect", {})
            state = client_a.session.get("signature_oauth_state", "")
            response = client_a.get(
                f"/signatures/integrations/google/callback?state={state}"
                "&error=access_denied&error_description=Denied+by+smoke"
            )
            check("integration_error_redirect", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                google_integration.refresh_from_db()
                check("integration_error_marked", google_integration.status == "error",
                      google_integration.status)
                check("integration_error_message",
                      "Denied by smoke" in google_integration.last_error, google_integration.last_error)

            response = client_a.post("/signatures/integrations/google/test", {})
            check("integration_test_redirect", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                google_integration.refresh_from_db()
                check("integration_test_no_refresh", "refresh token" in google_integration.last_error.lower(),
                      google_integration.last_error)
            response = client_a.post("/signatures/integrations/google/disconnect", {})
            check("integration_disconnect", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                google_integration.refresh_from_db()
                check("integration_disconnected", google_integration.status == "disconnected")
                check("integration_refresh_cleared", google_integration.refresh_token == "")

            response = client_a.post(
                "/signatures/integrations/microsoft",
                {
                    "display_name": "Microsoft smoke mailbox",
                    "client_id": f"client-{stamp}",
                    "directory_id": "common",
                    "scope": "offline_access MailSettings.ReadWrite openid email profile",
                    "auto_deploy": "on",
                    "graph_signature_path": "",
                    "bridge_url": "https://bridge.example.com/signature",
                    "client_secret": "",
                    "bridge_secret": "bridge-secret-value",
                },
            )
            check("microsoft_saved", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                microsoft = SignatureIntegration.objects.get(provider="microsoft")
                check("microsoft_bridge_stored", microsoft.bridge_url == "https://bridge.example.com/signature")
                check("microsoft_bridge_encrypted",
                      microsoft.bridge_secret.startswith("enc:v1:") and
                      microsoft.bridge_secret_plain == "bridge-secret-value")
                check("microsoft_scope", "MailSettings.ReadWrite" in microsoft.scope)
                check("microsoft_not_connected", not microsoft.is_connected)

            # ----------------------------------------------------------
            # Wallet design management
            # ----------------------------------------------------------
            response = client_a.post(
                "/signatures/wallet/new",
                {
                    "name": "Smoke digital card",
                    "platform": "google",
                    "style": "generic",
                    "logo_text": "SORA",
                    "organization_name": "Smoke Signatures",
                    "description": "Smoke wallet design",
                    "background_color": "#101820",
                    "foreground_color": "#FFFFFF",
                    "label_color": "#FFD700",
                    "is_default": "on",
                    "status": "active",
                    "extra_fields": '{"back_note": "Smoke note", "privacy_url": "https://example.com/privacy"}',
                },
            )
            check("wallet_design_created", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                design = WalletDesign.objects.filter(name="Smoke digital card").first()
                check("wallet_design_persisted", design is not None)
                check("wallet_design_fields", design and design.fields.get("back_note") == "Smoke note")
                check("wallet_design_default", design and design.is_default)

            # ----------------------------------------------------------
            # Rotating a public card invalidates the old link
            # ----------------------------------------------------------
            old_token = assignment_a1.public_token
            response = client_a.post(f"/signatures/employees/{assignment_a1.pk}/rotate", {})
            check("rotate_redirect", response.status_code == 302, response.status_code)
            with tenant_context(tenant_a):
                assignment_a1.refresh_from_db()
                check("rotate_token_changed", assignment_a1.public_token != old_token)
                check("rotate_audit", AuditLog.objects.filter(
                    action="signatures.card.rotate", record_id=assignment_a1.pk
                ).exists())
            check("rotate_old_link_404", client_a.get(f"/p/{old_token}").status_code == 404)
            check("rotate_new_link_ok", client_a.get(f"/p/{assignment_a1.public_token}").status_code == 200)

            # ----------------------------------------------------------
            # Submodule RBAC and navigation visibility
            # ----------------------------------------------------------
            viewer_password = runtime_password()
            grant_password = runtime_password()
            viewer = User.objects.create(
                username=f"smoke_sig_viewer_{stamp}",
                email=f"smoke.viewer.{stamp}@example.com",
                password=make_password(viewer_password),
                first_name="Vera",
                last_name="Viewer",
                role="viewer",
                status="active",
            )
            grant_user = User.objects.create(
                username=f"smoke_sig_grant_{stamp}",
                email=f"smoke.grant.{stamp}@example.com",
                password=make_password(grant_password),
                first_name="Gale",
                last_name="Employee",
                role="employee",
                status="active",
            )
            TenantMembership.objects.create(tenant=tenant_a, user=viewer, role="member")
            TenantMembership.objects.create(tenant=tenant_a, user=grant_user, role="member")
            with tenant_context(tenant_a):
                ModuleAccessGrant.objects.create(
                    user=grant_user,
                    module="signatures",
                    submodule="employees",
                    role="editor",
                    scope="tenant",
                    is_active=True,
                    granted_by=owner_a,
                )
            viewer_client = TestClient(headers={"host": "localhost"})
            assert viewer_client.login(email=viewer.email, password=viewer_password)
            response = viewer_client.get("/signatures/")
            viewer_page = response.content.decode("utf-8", "replace")
            check("viewer_dashboard", response.status_code == 200, response.status_code)
            check("viewer_templates", "Signature Templates" in viewer_page)
            check("viewer_nav_hides_manage", "Mailbox Connections" not in viewer_page and "Signature Settings" not in viewer_page)
            check("viewer_integrations_forbidden", viewer_client.get("/signatures/integrations").status_code == 403)
            check(
                "viewer_template_edit_forbidden",
                viewer_client.post(
                    f"/signatures/templates/{default_template.pk}/status", {"action": "archive"}
                ).status_code == 403,
            )

            grant_client = TestClient(headers={"host": "localhost"})
            assert grant_client.login(email=grant_user.email, password=grant_password)
            response = grant_client.get("/signatures/employees")
            grant_page = response.content.decode("utf-8", "replace")
            check("grant_employees_ok", response.status_code == 200, response.status_code)
            check("grant_nav_people", "People &amp; Cards" in grant_page or "People & Cards" in grant_page)
            check("grant_nav_hides_templates", "Signature Templates" not in grant_page)
            check("grant_templates_forbidden", grant_client.get("/signatures/templates").status_code == 403)
            check("grant_wallet_forbidden", grant_client.get("/signatures/wallet").status_code == 403)

            # ----------------------------------------------------------
            # Tenant isolation
            # ----------------------------------------------------------
            response = client_b.get("/signatures/employees")
            b_page = response.content.decode("utf-8", "replace")
            check("tenant_b_employees_page", response.status_code == 200, response.status_code)
            check("tenant_b_no_foreign_people", "Ada Signature" not in b_page and "Katherine Johnson" not in b_page)
            check("tenant_b_assignment_404",
                  client_b.get(f"/signatures/employees/{assignment_a1.pk}").status_code == 404)
            check("tenant_b_deploy_404",
                  client_b.post(f"/signatures/employees/{assignment_a1.pk}/deploy", {}).status_code == 404)
            check("tenant_b_public_b_ok", TestClient(headers={"host": "localhost"}).get(
                f"/p/{assignment_b.public_token}"
            ).status_code == 200)
            check("tenant_a_public_b_ok", client_a.get(f"/p/{assignment_b.public_token}").status_code == 200)

            # ----------------------------------------------------------
            # Licence manifest and route gating
            # ----------------------------------------------------------
            manifest = licence_manifest(tenant_a)
            check("manifest_standalone", manifest.get("plan_type") == "STANDALONE_SIGNATURES", manifest)
            check("manifest_modules", manifest.get("enabled_modules") == ["SORA_SIGNATURES"], manifest)
            module = SaasModule.objects.get(code="SORA_SIGNATURES")
            toggle_tenant_module(tenant_a, module, False, actor=owner_a)
            tenant_a.refresh_from_db()
            response = client_a.get("/signatures/")
            check("licence_disabled_route", response.status_code == 403, response.status_code)
            check("licence_disabled_manifest", licence_manifest(tenant_a).get("plan_type") == "NONE")
            toggle_tenant_module(tenant_a, module, True, actor=owner_a)
            tenant_a.refresh_from_db()
            response = client_a.get("/signatures/")
            check("licence_restored_route", response.status_code == 200, response.status_code)

            # ----------------------------------------------------------
            # Audit trail for every transaction
            # ----------------------------------------------------------
            with tenant_context(tenant_a):
                expected_actions = {
                    "signatures.settings.public": None,
                    "signatures.settings.apple": None,
                    "signatures.settings.google": None,
                    "signatures.template.update": default_template.pk,
                    "signatures.banner.create": banner.pk,
                    "signatures.assignment.create": assignment_a1.pk,
                    "signatures.deploy.manual": assignment_a1.pk,
                    "signatures.integration.update": google_integration.pk,
                    "signatures.wallet.design.create": design.pk,
                    "signatures.card.rotate": assignment_a1.pk,
                }
                for action, record_id in expected_actions.items():
                    query = AuditLog.objects.filter(action=action)
                    if record_id is not None:
                        query = query.filter(record_id=record_id)
                    check(f"audit_{action}", query.exists())

            raise Rollback
except Rollback:
    pass
finally:
    shutil.rmtree(tmp_media, ignore_errors=True)

print()
if failures:
    print(f"{len(failures)} FAILURE(S): {', '.join(failures)}")
    sys.exit(1)
print("All signature smoke checks passed.")
