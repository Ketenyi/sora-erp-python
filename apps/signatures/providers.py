"""Least-privilege mailbox adapters for signature publication.

Google Workspace exposes signature writes through the Gmail API with the
``gmail.settings.basic`` scope. Microsoft Graph exposes mailbox settings with
``MailSettings.ReadWrite`` but (as of 2026) does not publish a signature-write
endpoint, so Microsoft deployments use either a tenant-approvable bridge that
receives the rendered signature, or a Graph API profile path configured for
the tenant's environment. Both routes are stored on the integration record and
are audited like every other deployment.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from django.utils import timezone

from apps.core.crypto import encrypt_secret

logger = logging.getLogger(__name__)

MICROSOFT_SCOPE = "offline_access MailSettings.ReadWrite openid email profile"
GOOGLE_SCOPE = "openid email profile https://www.googleapis.com/auth/gmail.settings.basic"
GRAPH_BASE = "https://graph.microsoft.com/v1.0"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
MICROSOFT_AUTH_BASE = "https://login.microsoftonline.com"

_TOKEN_CACHE: dict[int, tuple[str, float]] = {}
_CACHE_LOCK = threading.Lock()


class ProviderError(RuntimeError):
    pass


def _safe_detail(payload, fallback: str) -> str:
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            message = error.get("message") or error.get("code")
            if message:
                return str(message)[:1200]
        if error:
            description = payload.get("error_description") or payload.get("error_message")
            return f"{error}: {description or ''}".strip()[:1200]
        if payload.get("message"):
            return str(payload["message"])[:1200]
    return fallback[:1200]


def _request(
    method: str,
    url: str,
    *,
    payload: dict | None = None,
    form: dict | None = None,
    headers: dict | None = None,
    timeout: int = 20,
) -> tuple[int, dict | str]:
    body = None
    merged = {"Accept": "application/json", "User-Agent": "SORA-ERP-Signatures/1.0"}
    merged.update(headers or {})
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        merged["Content-Type"] = "application/json"
    elif form is not None:
        body = urlencode(form).encode("utf-8")
        merged["Content-Type"] = "application/x-www-form-urlencoded"
    request = Request(url, data=body, method=method.upper(), headers=merged)
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(512_000)
            status = response.status
    except HTTPError as error:
        raw = error.read(512_000) if error.fp else b""
        status = error.code
    except (URLError, TimeoutError, OSError) as error:
        raise ProviderError(f"Could not reach the provider: {error}") from error
    text = raw.decode("utf-8", "replace")
    if "json" in (text[:1] or "") or text.lstrip().startswith(("{", "[")):
        try:
            return status, json.loads(text)
        except json.JSONDecodeError:
            pass
    return status, text


def _require_success(status: int, payload, action: str) -> dict | str:
    if 200 <= status < 300:
        return payload
    raise ProviderError(f"{action} failed ({status}): {_safe_detail(payload, 'provider rejected the request')}")


def _default_scope(integration) -> str:
    return (
        (integration.scope or "").strip()
        or (GOOGLE_SCOPE if integration.provider == "google" else MICROSOFT_SCOPE)
    )


def _microsoft_authority(integration) -> str:
    directory = (integration.directory_id or "").strip() or "common"
    if not re.fullmatch(r"[A-Za-z0-9.\-]{1,100}", directory):
        return "common"
    return directory


def authorization_url(integration, redirect_uri: str, state: str) -> str:
    scope = _default_scope(integration)
    if integration.provider == "google":
        query = urlencode(
            {
                "client_id": integration.client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": scope,
                "access_type": "offline",
                "include_granted_scopes": "true",
                "prompt": "consent",
                "state": state,
            }
        )
        return f"{GOOGLE_AUTH_URL}?{query}"
    authority = _microsoft_authority(integration)
    query = urlencode(
        {
            "client_id": integration.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "response_mode": "query",
            "scope": scope,
            "state": state,
        }
    )
    return f"{MICROSOFT_AUTH_BASE}/{authority}/oauth2/v2.0/authorize?{query}"


def exchange_code(integration, code: str, redirect_uri: str) -> str:
    secret = integration.client_secret_plain
    if not integration.client_id or not secret:
        raise ProviderError("Save the client ID and client secret before connecting.")
    if integration.provider == "google":
        status, payload = _request(
            "POST",
            GOOGLE_TOKEN_URL,
            form={
                "code": code,
                "client_id": integration.client_id,
                "client_secret": secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
    else:
        authority = _microsoft_authority(integration)
        status, payload = _request(
            "POST",
            f"{MICROSOFT_AUTH_BASE}/{authority}/oauth2/v2.0/token",
            form={
                "code": code,
                "client_id": integration.client_id,
                "client_secret": secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
                "scope": _default_scope(integration),
            },
        )
    data = _require_success(status, payload, "Authorization code exchange")
    if not isinstance(data, dict) or not data.get("refresh_token"):
        raise ProviderError(
            "The provider did not return a refresh token. Reconnect and approve offline access."
        )
    access_token = data.get("access_token") or ""
    integration.refresh_token = encrypt_secret(data["refresh_token"])
    integration.updated_at = timezone.now()
    integration.save(update_fields=["refresh_token", "updated_at"])
    with _CACHE_LOCK:
        _TOKEN_CACHE[integration.pk] = (
            access_token,
            time.time() + max(int(data.get("expires_in") or 3600) - 60, 60),
        )
    return access_token


def _refresh_access_token(integration) -> str:
    refresh = integration.refresh_token_plain
    if not refresh:
        raise ProviderError("Reconnect this mailbox: no refresh token is stored.")
    secret = integration.client_secret_plain
    if not integration.client_id or not secret:
        raise ProviderError("The OAuth client ID or secret is missing.")
    if integration.provider == "google":
        status, payload = _request(
            "POST",
            GOOGLE_TOKEN_URL,
            form={
                "client_id": integration.client_id,
                "client_secret": secret,
                "refresh_token": refresh,
                "grant_type": "refresh_token",
            },
        )
    else:
        authority = _microsoft_authority(integration)
        status, payload = _request(
            "POST",
            f"{MICROSOFT_AUTH_BASE}/{authority}/oauth2/v2.0/token",
            form={
                "client_id": integration.client_id,
                "client_secret": secret,
                "refresh_token": refresh,
                "grant_type": "refresh_token",
                "scope": _default_scope(integration),
            },
        )
    data = _require_success(status, payload, "Token refresh")
    if not isinstance(data, dict) or not data.get("access_token"):
        raise ProviderError("The provider returned no access token.")
    if data.get("refresh_token"):
        integration.refresh_token = encrypt_secret(data["refresh_token"])
        integration.updated_at = timezone.now()
        integration.save(update_fields=["refresh_token", "updated_at"])
    token = data["access_token"]
    with _CACHE_LOCK:
        _TOKEN_CACHE[integration.pk] = (
            token,
            time.time() + max(int(data.get("expires_in") or 3600) - 60, 60),
        )
    return token


def access_token(integration, *, force: bool = False) -> str:
    with _CACHE_LOCK:
        cached = _TOKEN_CACHE.get(integration.pk)
    if not force and cached and cached[1] > time.time():
        return cached[0]
    return _refresh_access_token(integration)


def fetch_account_email(integration, token: str) -> str:
    if integration.provider == "google":
        status, payload = _request(
            "GET",
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {token}"},
        )
        data = _require_success(status, payload, "Reading the Google profile")
        return str(data.get("email") or "")[:255] if isinstance(data, dict) else ""
    status, payload = _request(
        "GET",
        f"{GRAPH_BASE}/me?$select=mail,userPrincipalName",
        headers={"Authorization": f"Bearer {token}"},
    )
    data = _require_success(status, payload, "Reading the Microsoft profile")
    if isinstance(data, dict):
        return str(data.get("mail") or data.get("userPrincipalName") or "")[:255]
    return ""


def test_connection(integration) -> tuple[str, str]:
    token = access_token(integration, force=True)
    if integration.provider == "google":
        status, payload = _request(
            "GET",
            "https://gmail.googleapis.com/gmail/v1/users/me/settings/sendAs",
            headers={"Authorization": f"Bearer {token}"},
        )
        data = _require_success(status, payload, "Reading Gmail send-as settings")
        send_as = data.get("sendAs", []) if isinstance(data, dict) else []
        default = next((row.get("sendAsEmail") for row in send_as if row.get("isDefault")), None)
        email = fetch_account_email(integration, token)
        return email, f"Connected to Gmail. Default send-as identity: {default or email or 'not set'}."
    status, payload = _request(
        "GET",
        f"{GRAPH_BASE}/me/mailboxSettings",
        headers={"Authorization": f"Bearer {token}"},
    )
    _require_success(status, payload, "Reading Microsoft mailbox settings")
    email = fetch_account_email(integration, token)
    mode = "bridge" if integration.bridge_url else ("graph profile" if integration.graph_signature_path else "read-only")
    return email, f"Connected to Microsoft 365 ({mode} signature delivery)."


def _bridge_deploy(integration, *, to_email, html, text, display_name, base_url) -> tuple[int, str]:
    secret = integration.bridge_secret_plain
    if not secret:
        raise ProviderError("The Microsoft signature bridge secret is missing.")
    body = json.dumps(
        {
            "action": "set_signature",
            "email": to_email,
            "display_name": display_name,
            "html": html,
            "text": text,
            "public_base_url": base_url,
            "source": "sora-erp",
        },
        separators=(",", ":"),
    ).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {secret}",
        "Content-Type": "application/json",
        "X-Sora-Signature": hmac.new(secret.encode(), body, hashlib.sha256).hexdigest(),
        "Accept": "application/json",
    }
    request = Request(integration.bridge_url, data=body, method="POST", headers=headers)
    try:
        with urlopen(request, timeout=25) as response:
            raw = response.read(64_000)
            status = response.status
    except HTTPError as error:
        raw = error.read(64_000) if error.fp else b""
        status = error.code
    except (URLError, TimeoutError, OSError) as error:
        raise ProviderError(f"The Microsoft signature bridge could not be reached: {error}") from error
    text_body = raw.decode("utf-8", "replace")
    if 200 <= status < 300:
        return status, "Signature delivered through the Microsoft 365 bridge."
    raise ProviderError(f"The bridge rejected the signature ({status}): {text_body[:600]}")


def deploy_signature(
    integration,
    *,
    to_email: str,
    html: str,
    text: str,
    display_name: str,
    base_url: str,
    extra: dict | None = None,
) -> tuple[int, str]:
    if not to_email:
        raise ProviderError("This employee has no work email address.")
    token = access_token(integration)
    if integration.provider == "google":
        url = (
            "https://gmail.googleapis.com/gmail/v1/users/me/settings/sendAs/"
            + quote(to_email, safe="@")
        )
        status, payload = _request(
            "PUT",
            url,
            payload={"signature": html},
            headers={"Authorization": f"Bearer {token}"},
        )
        if status == 404:
            raise ProviderError(
                f"Gmail has no send-as identity for {to_email}. Verify the address under "
                "Gmail settings first, then redeploy."
            )
        _require_success(status, payload, "Setting the Gmail signature")
        return status, "Gmail signature published."

    if integration.bridge_url:
        return _bridge_deploy(
            integration,
            to_email=to_email,
            html=html,
            text=text,
            display_name=display_name,
            base_url=base_url,
        )
    path = (integration.graph_signature_path or "").strip()
    if not path:
        raise ProviderError(
            "Microsoft Graph does not currently expose a signature-write endpoint. "
            "Configure a Microsoft 365 signature bridge (recommended), or set a Graph "
            "signature path for a tenant API profile that supports mailbox signature writes."
        )
    if not path.startswith("/"):
        path = "/" + path
    status, payload = _request(
        "PATCH",
        GRAPH_BASE + path,
        payload={"signature": {"html": html, "text": text}},
        headers={"Authorization": f"Bearer {token}"},
    )
    _require_success(status, payload, "Writing the Microsoft mailbox signature")
    return status, "Microsoft 365 signature published through the Graph profile."


__all__ = [
    "GOOGLE_SCOPE",
    "MICROSOFT_SCOPE",
    "ProviderError",
    "access_token",
    "authorization_url",
    "deploy_signature",
    "exchange_code",
    "fetch_account_email",
    "test_connection",
]
