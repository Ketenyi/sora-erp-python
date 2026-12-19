"""Apple Wallet and Google Wallet pass builders.

Apple passes are signed locally with the tenant's Pass Type ID certificate and
the Apple WWDR intermediate. Google Wallet passes are generated as signed save
links backed by a service account. Both credential sets are stored encrypted
in workspace settings; no credential is ever exposed to the browser.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import time
import zipfile
from urllib.parse import urlparse

from django.conf import settings
from django.core.files.storage import default_storage
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

from apps.core.crypto import decrypt_secret
from apps.core.services import get_company_settings
from apps.signatures.models import WalletDesign, WalletPass
from apps.signatures.providers import ProviderError, _request, _require_success
from apps.signatures.services import absolute_url, asset_url, normalize_base_url, public_base_url

logger = logging.getLogger(__name__)

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_WALLET_API = "https://walletobjects.googleapis.com/walletobjects/v1"
GOOGLE_WALLET_SCOPE = "https://www.googleapis.com/auth/wallet_object.issuer"

APPLE_KEYS = {
    "team_id": "apple_wallet_team_id",
    "pass_type_id": "apple_wallet_pass_type_id",
    "certificate": "apple_wallet_certificate",
    "certificate_password": "apple_wallet_certificate_password",
    "wwdr": "apple_wallet_wwdr_certificate",
}
GOOGLE_KEYS = {
    "issuer_id": "google_wallet_issuer_id",
    "service_email": "google_wallet_service_email",
    "private_key": "google_wallet_private_key",
    "class_suffix": "google_wallet_class_suffix",
}


class WalletError(RuntimeError):
    pass


def _values() -> dict[str, str]:
    return get_company_settings()


def apple_configured() -> bool:
    values = _values()
    return all(values.get(key) for key in APPLE_KEYS.values())


def google_configured() -> bool:
    values = _values()
    return all(
        values.get(key)
        for key in (GOOGLE_KEYS["issuer_id"], GOOGLE_KEYS["service_email"], GOOGLE_KEYS["private_key"])
    )


def wallet_status() -> dict:
    values = _values()
    return {
        "apple": apple_configured(),
        "google": google_configured(),
        "apple_team_id": values.get(APPLE_KEYS["team_id"], ""),
        "apple_pass_type_id": values.get(APPLE_KEYS["pass_type_id"], ""),
        "google_issuer_id": values.get(GOOGLE_KEYS["issuer_id"], ""),
        "google_service_email": values.get(GOOGLE_KEYS["service_email"], ""),
        "google_class_suffix": values.get(GOOGLE_KEYS["class_suffix"], "") or "sora_card",
    }


def _design_for(pass_record: WalletPass) -> WalletDesign:
    if pass_record.design_id:
        return pass_record.design
    design = WalletDesign.objects.filter(
        platform=pass_record.platform, status="active", is_default=True
    ).first() or WalletDesign.objects.filter(platform=pass_record.platform, status="active").first()
    if design is None:
        raise WalletError("Create a wallet card design before generating passes.")
    pass_record.design = design
    pass_record.save(update_fields=["design", "updated_at"])
    return design


def ensure_wallet_pass(assignment, platform: str) -> WalletPass:
    if platform not in {"apple", "google"}:
        raise WalletError("Unknown wallet platform.")
    design = WalletDesign.objects.filter(
        platform=platform, status="active", is_default=True
    ).first() or WalletDesign.objects.filter(platform=platform, status="active").first()
    pass_record, created = WalletPass.objects.get_or_create(
        assignment=assignment, platform=platform, defaults={"design": design}
    )
    changed = []
    if design is not None and pass_record.design_id != design.pk:
        pass_record.design = design
        changed.append("design")
    if not pass_record.auth_token_plain:
        pass_record.rotate_auth_token()
    if changed:
        pass_record.updated_at = timezone.now()
        pass_record.save(update_fields=[*changed, "updated_at"])
    if pass_record.status == "voided" and assignment.card_is_live:
        pass_record.status = "active"
        pass_record.save(update_fields=["status", "updated_at"])
    return pass_record


def _hex_rgb(value: str, fallback: str = "#0F172A") -> tuple[int, int, int]:
    candidate = (value or fallback).strip().lstrip("#")
    if len(candidate) != 6:
        candidate = fallback.lstrip("#")
    try:
        return int(candidate[0:2], 16), int(candidate[2:4], 16), int(candidate[4:6], 16)
    except ValueError:
        return 15, 23, 42


def _hex_css(value: str, fallback: str = "#0F172A") -> str:
    r, g, b = _hex_rgb(value, fallback)
    return f"rgb({r}, {g}, {b})"


def _load_asset_image(path: str) -> Image.Image | None:
    if not path:
        return None
    try:
        with default_storage.open(path, "rb") as handle:
            return Image.open(handle).convert("RGBA")
    except Exception:
        return None


def _font(size: int, bold: bool = True):
    for name in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _fit(image: Image.Image, width: int, height: int) -> Image.Image:
    ratio = min(width / image.width, height / image.height)
    resized = image.resize(
        (max(int(image.width * ratio), 1), max(int(image.height * ratio), 1)),
        Image.Resampling.LANCZOS,
    )
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    canvas.paste(resized, ((width - resized.width) // 2, (height - resized.height) // 2), resized)
    return canvas


def _apple_icon(design: WalletDesign, assignment, size: int) -> bytes:
    background = _hex_rgb(design.background_color)
    foreground = _hex_rgb(design.foreground_color, "#FFFFFF")
    logo = _load_asset_image(design.logo.file_path if design.logo else "")
    canvas = Image.new("RGBA", (size, size), background + (255,))
    if logo is not None:
        inner = max(int(size * 0.74), 1)
        fitted = _fit(logo, inner, inner)
        canvas.paste(fitted, ((size - inner) // 2, (size - inner) // 2), fitted)
    else:
        draw = ImageDraw.Draw(canvas)
        draw.rounded_rectangle(
            (int(size * 0.13), int(size * 0.13), int(size * 0.87), int(size * 0.87)),
            radius=max(int(size * 0.16), 2),
            fill=foreground + (255,),
        )
        text = (assignment.initials or "S")[:2]
        font = _font(max(int(size * 0.36), 6))
        draw.text(
            (size / 2, size / 2 + size * 0.02),
            text,
            font=font,
            fill=background + (255,),
            anchor="mm",
        )
    buffer = io.BytesIO()
    canvas.save(buffer, format="PNG")
    return buffer.getvalue()


def _apple_logo(design: WalletDesign, assignment, width: int = 160, height: int = 50) -> bytes:
    foreground = _hex_rgb(design.foreground_color, "#FFFFFF")
    logo = _load_asset_image(design.logo.file_path if design.logo else "")
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if logo is not None:
        fitted = _fit(logo, width, height)
        canvas.paste(fitted, (0, 0), fitted)
    else:
        draw = ImageDraw.Draw(canvas)
        text = (design.logo_text or assignment.resolved_display_name or "")[:22]
        font = _font(20)
        draw.text((4, height / 2), text, font=font, fill=foreground + (255,), anchor="lm")
    buffer = io.BytesIO()
    canvas.save(buffer, format="PNG")
    return buffer.getvalue()


def _apple_identity(values: dict, password: str):
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509 import load_der_x509_certificate, load_pem_x509_certificate

    encoded = decrypt_secret(values.get(APPLE_KEYS["certificate"], ""))
    if not encoded:
        raise WalletError("The Apple Pass Type ID certificate is not configured.")
    try:
        identity = pkcs12.load_key_and_certificates(
            base64.b64decode(encoded), password.encode() if password else None
        )
    except Exception as exc:
        raise WalletError(f"The Apple certificate could not be opened: {exc}") from exc
    key, certificate, additional = identity
    if key is None or certificate is None:
        raise WalletError("The Apple certificate file must contain both a key and a certificate.")
    wwdr_encoded = decrypt_secret(values.get(APPLE_KEYS["wwdr"], ""))
    if not wwdr_encoded:
        raise WalletError("The Apple WWDR intermediate certificate is not configured.")
    raw = base64.b64decode(wwdr_encoded)
    try:
        if b"-----BEGIN" in raw:
            wwdr = load_pem_x509_certificate(raw)
        else:
            wwdr = load_der_x509_certificate(raw)
    except Exception as exc:
        raise WalletError(f"The Apple WWDR certificate could not be read: {exc}") from exc
    return key, certificate, wwdr, list(additional or [])


def _apple_pass_json(pass_record: WalletPass, design: WalletDesign, base: str) -> dict:
    values = _values()
    assignment = pass_record.assignment
    employee = assignment.employee
    company_name = values.get("company_name", "")
    definition = design.fields if isinstance(design.fields, dict) else {}
    labels = definition.get("labels") if isinstance(definition.get("labels"), dict) else {}
    public_url = absolute_url(assignment.public_path, base) if assignment.card_is_live else ""
    website = assignment.website or values.get("company_website", "")
    title = assignment.resolved_job_title
    organization = design.organization_name or company_name

    primary = [{"key": "name", "label": "", "value": assignment.resolved_display_name}]
    secondary = []
    if title:
        secondary.append({"key": "title", "label": labels.get("job_title", "Role"), "value": title})
    if organization:
        secondary.append({"key": "company", "label": labels.get("company", "Company"), "value": organization})
    auxiliary = []
    if assignment.resolved_email:
        auxiliary.append(
            {"key": "email", "label": labels.get("email", "Email"), "value": assignment.resolved_email}
        )
    if assignment.resolved_phone:
        auxiliary.append(
            {"key": "phone", "label": labels.get("phone", "Phone"), "value": assignment.resolved_phone}
        )
    back = []
    if website:
        back.append({"key": "website", "label": "Website", "value": website})
    if public_url:
        back.append({"key": "card", "label": "Digital card", "value": public_url})
    if definition.get("back_note"):
        back.append({"key": "note", "label": "Note", "value": str(definition["back_note"])[:400]})
    if definition.get("privacy_url"):
        back.append({"key": "privacy", "label": "Privacy", "value": str(definition["privacy_url"])[:400]})

    style = design.style if design.style in {"storeCard", "generic", "eventTicket"} else "storeCard"
    payload = {
        "formatVersion": 1,
        "passTypeIdentifier": values.get(APPLE_KEYS["pass_type_id"], ""),
        "serialNumber": pass_record.serial,
        "teamIdentifier": values.get(APPLE_KEYS["team_id"], ""),
        "organizationName": organization,
        "description": design.description or "Digital business card",
        "logoText": design.logo_text or organization,
        "foregroundColor": _hex_css(design.foreground_color, "#FFFFFF"),
        "backgroundColor": _hex_css(design.background_color, "#0F172A"),
        "labelColor": _hex_css(design.label_color, "#126EF5"),
        "groupingIdentifier": f"sora-{assignment.tenant_id}",
        "userInfo": {"employee": employee.employee_code, "tenant": assignment.tenant_id},
        "voided": pass_record.status == "voided",
        style: {
            "primaryFields": primary,
            "secondaryFields": secondary[:3],
            "auxiliaryFields": auxiliary[:3],
            "backFields": back[:12],
        },
    }
    token = pass_record.auth_token_plain
    if base:
        payload["webServiceURL"] = absolute_url("/wallet/apple", base)
        if token:
            payload["authenticationToken"] = token
    barcode_message = public_url or website or ""
    if barcode_message:
        payload["barcodes"] = [
            {
                "format": "PKBARCODE_FORMAT_QR",
                "message": barcode_message,
                "messageEncoding": "iso-8859-1",
                "altText": public_url or organization,
            }
        ]
    return payload


def build_apple_pass(pass_record: WalletPass, *, base_url: str = "") -> tuple[bytes, str]:
    if not apple_configured():
        raise WalletError(
            "Apple Wallet is not configured. Add the Pass Type ID, Team ID, signing certificate "
            "and WWDR certificate in Signatures → Settings."
        )
    values = _values()
    password = decrypt_secret(values.get(APPLE_KEYS["certificate_password"], ""))
    key, certificate, wwdr, additional = _apple_identity(values, password)
    design = _design_for(pass_record)
    base = normalize_base_url(base_url) or public_base_url()
    pass_json = _apple_pass_json(pass_record, design, base)
    files: dict[str, bytes] = {
        "pass.json": json.dumps(pass_json, ensure_ascii=False).encode("utf-8"),
        "icon.png": _apple_icon(design, pass_record.assignment, 29),
        "icon@2x.png": _apple_icon(design, pass_record.assignment, 58),
        "icon@3x.png": _apple_icon(design, pass_record.assignment, 87),
        "logo.png": _apple_logo(design, pass_record.assignment, 160, 50),
        "logo@2x.png": _apple_logo(design, pass_record.assignment, 320, 100),
    }
    manifest = {
        name: hashlib.sha1(content).hexdigest() for name, content in files.items()
    }
    manifest_bytes = json.dumps(manifest, separators=(",", ":")).encode("utf-8")
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.serialization import Encoding, pkcs7

    try:
        signer = (
            pkcs7.PKCS7SignatureBuilder()
            .set_data(manifest_bytes)
            .add_signer(certificate, key, hashes.SHA256())
            .add_certificate(wwdr)
        )
        for extra in additional:
            if extra is not None:
                signer = signer.add_certificate(extra)
        signature = signer.sign(Encoding.DER, [pkcs7.PKCS7Options.DetachedSignature])
    except Exception as exc:
        raise WalletError(f"The Apple pass could not be signed: {exc}") from exc

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
        archive.writestr("manifest.json", manifest_bytes)
        archive.writestr("signature", signature)
    pass_record.last_built_at = timezone.now()
    pass_record.last_error = ""
    pass_record.save(update_fields=["last_built_at", "last_error", "updated_at"])
    filename = f"{pass_record.serial}.pkpass"
    return output.getvalue(), filename


def _google_object(pass_record: WalletPass, design: WalletDesign, base: str) -> dict:
    values = _values()
    assignment = pass_record.assignment
    issuer = values.get(GOOGLE_KEYS["issuer_id"], "")
    suffix = values.get(GOOGLE_KEYS["class_suffix"], "") or "sora_card"
    class_id = f"{issuer}.{suffix}"
    object_id = f"{issuer}.{pass_record.serial}"
    company_name = values.get("company_name", "")
    public_url = absolute_url(assignment.public_path, base) if assignment.card_is_live else ""
    website = assignment.website or values.get("company_website", "")
    organization = design.organization_name or company_name

    text_modules = []
    if assignment.resolved_email:
        text_modules.append({"header": "Email", "body": assignment.resolved_email, "id": "email"})
    if assignment.resolved_phone:
        text_modules.append({"header": "Phone", "body": assignment.resolved_phone, "id": "phone"})
    if website:
        text_modules.append({"header": "Website", "body": website, "id": "website"})
    definition = design.fields if isinstance(design.fields, dict) else {}
    if definition.get("back_note"):
        text_modules.append({"header": "Note", "body": str(definition["back_note"])[:400], "id": "note"})

    links = []
    if public_url:
        links.append({"uri": public_url, "description": "Digital business card"})
    if website:
        links.append({"uri": website, "description": "Website"})
    if definition.get("privacy_url"):
        links.append({"uri": str(definition["privacy_url"]), "description": "Privacy"})

    payload = {
        "id": object_id,
        "classId": class_id,
        "state": "ACTIVE" if pass_record.status == "active" else "INACTIVE",
        "cardTitle": {"defaultValue": {"language": "en", "value": organization or "Digital card"}},
        "header": {"defaultValue": {"language": "en", "value": assignment.resolved_display_name}},
        "subheader": {
            "defaultValue": {
                "language": "en",
                "value": assignment.resolved_job_title or organization,
            }
        },
        "hexBackgroundColor": design.background_color,
        "textModulesData": text_modules[:10],
        "linksModuleData": {"uris": links[:10]} if links else {},
        "barcode": {
            "type": "QR_CODE",
            "value": public_url or website or object_id,
            "alternateText": public_url or object_id,
        },
    }
    logo = design.logo or (assignment.template.logo if assignment.template else None)
    logo_url = asset_url(logo, base) if logo else ""
    if logo_url:
        payload["logo"] = {"sourceUri": {"uri": logo_url}, "contentDescription": {"defaultValue": {"language": "en", "value": organization}}}
    pass_record.google_object_id = object_id
    pass_record.save(update_fields=["google_object_id", "updated_at"])
    return payload


def _google_access_token(values: dict[str, str]) -> str:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    service_email = values.get(GOOGLE_KEYS["service_email"], "")
    private_key_pem = decrypt_secret(values.get(GOOGLE_KEYS["private_key"], ""))
    if not service_email or not private_key_pem:
        raise WalletError("Google Wallet service account settings are incomplete.")
    now = int(time.time())
    header = {"alg": "RS256", "typ": "JWT"}
    claims = {
        "iss": service_email,
        "scope": GOOGLE_WALLET_SCOPE,
        "aud": GOOGLE_TOKEN_URL,
        "iat": now,
        "exp": now + 3600,
    }
    try:
        key = serialization.load_pem_private_key(private_key_pem.encode(), password=None)
    except Exception as exc:
        raise WalletError(f"The Google service account key could not be read: {exc}") from exc

    def encode(part: dict) -> str:
        return base64.urlsafe_b64encode(
            json.dumps(part, separators=(",", ":")).encode()
        ).rstrip(b"=").decode()

    signing_input = f"{encode(header)}.{encode(claims)}"
    signature = key.sign(signing_input.encode(), padding.PKCS1v15(), hashes.SHA256())
    assertion = signing_input + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
    status, payload = _request(
        "POST",
        GOOGLE_TOKEN_URL,
        form={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion,
        },
    )
    data = _require_success(status, payload, "Google Wallet service-account sign-in")
    return str(data.get("access_token") or "")


def _ensure_google_class(payload: dict, values: dict[str, str]) -> None:
    token = _google_access_token(values)
    class_id = payload["classId"]
    headers = {"Authorization": f"Bearer {token}"}
    status, response = _request("GET", f"{GOOGLE_WALLET_API}/genericClass/{class_id}", headers=headers)
    if status == 404:
        issuer = values.get(GOOGLE_KEYS["issuer_id"], "")
        suffix = values.get(GOOGLE_KEYS["class_suffix"], "") or "sora_card"
        company = values.get("company_name", "Digital business card")
        class_body = {
            "id": class_id,
            "issuerName": company,
            "reviewStatus": "UNDER_REVIEW",
            "hexBackgroundColor": values.get("primary_color", "#0F172A"),
            "displayName": {"defaultValue": {"language": "en", "value": company}},
        }
        status, response = _request(
            "POST",
            f"{GOOGLE_WALLET_API}/genericClass",
            payload=class_body,
            headers=headers,
        )
        if status not in {200, 201, 409}:
            raise ProviderError(
                f"Could not create the Google Wallet class ({status}): {response}"
            )
    elif status >= 400:
        raise ProviderError(f"Could not read the Google Wallet class ({status}): {response}")


def _google_save_jwt(payload: dict, values: dict[str, str], base: str) -> str:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    service_email = values.get(GOOGLE_KEYS["service_email"], "")
    private_key_pem = decrypt_secret(values.get(GOOGLE_KEYS["private_key"], ""))
    if not service_email or not private_key_pem:
        raise WalletError("Google Wallet service account settings are incomplete.")
    parsed = urlparse(base)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise WalletError("Set a public base URL before generating Google Wallet links.")
    key = serialization.load_pem_private_key(private_key_pem.encode(), password=None)
    now = int(time.time())
    header = {"alg": "RS256", "typ": "JWT"}
    claims = {
        "iss": service_email,
        "aud": "google",
        "typ": "savetowallet",
        "iat": now,
        "exp": now + 3600,
        "origins": [f"{parsed.scheme}://{parsed.netloc}"],
        "payload": {"genericObjects": [payload]},
    }

    def encode(part: dict) -> str:
        return base64.urlsafe_b64encode(
            json.dumps(part, separators=(",", ":")).encode()
        ).rstrip(b"=").decode()

    signing_input = f"{encode(header)}.{encode(claims)}"
    signature = key.sign(signing_input.encode(), padding.PKCS1v15(), hashes.SHA256())
    return signing_input + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()


def build_google_save_url(pass_record: WalletPass, *, base_url: str = "") -> str:
    if not google_configured():
        raise WalletError(
            "Google Wallet is not configured. Add the issuer ID, service account email and "
            "private key in Signatures → Settings."
        )
    values = _values()
    design = _design_for(pass_record)
    base = normalize_base_url(base_url) or public_base_url()
    payload = _google_object(pass_record, design, base)
    _ensure_google_class(payload, values)
    token = _google_save_jwt(payload, values, base)
    pass_record.last_built_at = timezone.now()
    pass_record.last_error = ""
    pass_record.save(update_fields=["last_built_at", "last_error", "updated_at"])
    return f"https://pay.google.com/gp/v/save/{token}"


__all__ = [
    "WalletError",
    "apple_configured",
    "build_apple_pass",
    "build_google_save_url",
    "ensure_wallet_pass",
    "google_configured",
    "wallet_status",
]
