"""Forms for templates, campaign banners, cards, providers and wallet setup."""

from __future__ import annotations

import base64
import json
import re
from urllib.parse import urlparse

from django import forms
from django.core.files.uploadedfile import UploadedFile
from django.utils import timezone

from apps.core.crypto import encrypt_secret
from apps.core.models import Employee
from apps.core.services import get_company_settings, save_company_settings
from apps.core.uploads import save_tenant_upload
from apps.signatures.models import (
    EmployeeSignature,
    SignatureAsset,
    SignatureBanner,
    SignatureIntegration,
    SignatureTemplate,
    WalletDesign,
)
from apps.signatures.providers import GOOGLE_SCOPE, MICROSOFT_SCOPE

IMAGE_TYPES = {"png", "jpg", "jpeg", "webp", "gif"}
MAX_IMAGE_BYTES = 3 * 1024 * 1024
SAFE_PROVIDER_SCOPES = {
    "google": {
        "openid",
        "email",
        "profile",
        "https://www.googleapis.com/auth/gmail.settings.basic",
    },
    "microsoft": {"offline_access", "MailSettings.ReadWrite", "openid", "email", "profile"},
}
REQUIRED_PROVIDER_SCOPE = {
    "google": "https://www.googleapis.com/auth/gmail.settings.basic",
    "microsoft": "MailSettings.ReadWrite",
}


class SignatureFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                continue
            if isinstance(field.widget, (forms.CheckboxSelectMultiple, forms.SelectMultiple)):
                field.widget.attrs.setdefault("class", "form-control")
                continue
            css = field.widget.attrs.get("class", "")
            if "form-control" not in css:
                field.widget.attrs["class"] = (css + " form-control").strip()


def _upload_asset(upload: UploadedFile | None, *, kind: str, user_id: int | None) -> SignatureAsset | None:
    if upload is None:
        return None
    suffix = upload.name.rsplit(".", 1)[-1].lower() if "." in upload.name else ""
    if suffix not in IMAGE_TYPES:
        raise forms.ValidationError("Upload a PNG, JPG, WEBP or GIF image.")
    if upload.size > MAX_IMAGE_BYTES:
        raise forms.ValidationError("Images must be 3 MB or smaller.")
    from PIL import Image

    try:
        image = Image.open(upload)
        image.verify()
        width, height = image.size
        image_format = (image.format or "").lower()
    except Exception as exc:
        raise forms.ValidationError("That file is not a valid image.") from exc
    upload.seek(0)
    path = save_tenant_upload("signatures", upload)
    return SignatureAsset.objects.create(
        kind=kind,
        file_path=path,
        original_name=upload.name[:255],
        content_type=upload.content_type or f"image/{image_format}",
        byte_size=upload.size,
        width=width,
        height=height,
        created_by=user_id,
    )


def _asset_file_paths():
    return SignatureAsset.objects.all()


class SignatureTemplateForm(SignatureFormMixin, forms.ModelForm):
    logo_upload = forms.FileField(required=False, label="Logo image")
    html_template = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 18, "class": "code-editor", "spellcheck": "false"}),
        label="HTML layout",
        help_text="Use the placeholders listed on the page. Scripts, frames and remote CSS are removed.",
    )
    text_template = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 7, "class": "code-editor", "spellcheck": "false"}),
        label="Plain-text layout",
    )
    accent_color = forms.CharField(
        required=False, widget=forms.TextInput(attrs={"type": "color"}), label="Accent"
    )
    ink_color = forms.CharField(
        required=False, widget=forms.TextInput(attrs={"type": "color"}), label="Text"
    )
    background_color = forms.CharField(
        required=False, widget=forms.TextInput(attrs={"type": "color"}), label="Background"
    )

    class Meta:
        model = SignatureTemplate
        fields = [
            "name",
            "description",
            "layout",
            "status",
            "accent_color",
            "ink_color",
            "background_color",
            "font_family",
            "html_template",
            "text_template",
            "default_banner",
            "is_default",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["default_banner"].queryset = SignatureBanner.objects.filter(
            status__in=["active", "paused"]
        )
        self.fields["default_banner"].empty_label = "No default banner"
        self.fields["accent_color"].initial = self.instance.accent_color or "#126EF5"
        self.fields["ink_color"].initial = self.instance.ink_color or "#111827"
        self.fields["background_color"].initial = self.instance.background_color or "#FFFFFF"
        self.fields["font_family"].initial = (
            self.instance.font_family or "Arial, Helvetica, sans-serif"
        )

    def clean_font_family(self):
        value = (self.cleaned_data.get("font_family") or "").strip()
        if not value:
            return "Arial, Helvetica, sans-serif"
        if len(value) > 120 or any(token in value.lower() for token in ("<", ">", "url(", "expression")):
            raise forms.ValidationError("Use a plain CSS font stack, for example Arial, sans-serif.")
        return value

    def clean_html_template(self):
        value = (self.cleaned_data.get("html_template") or "").strip()
        if len(value) < 20:
            raise forms.ValidationError("The layout is too short to render a signature.")
        if len(value) > 200_000:
            raise forms.ValidationError("The layout is too large (200 KB maximum).")
        return value

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("accent_color"):
            cleaned["accent_color"] = "#126EF5"
        if not cleaned.get("ink_color"):
            cleaned["ink_color"] = "#111827"
        if not cleaned.get("background_color"):
            cleaned["background_color"] = "#FFFFFF"
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        upload = self.cleaned_data.get("logo_upload")
        if upload:
            instance.logo = _upload_asset(upload, kind="logo", user_id=getattr(self, "user_id", None))
        if commit:
            instance.save()
        return instance


class SignatureBannerForm(SignatureFormMixin, forms.ModelForm):
    image_upload = forms.FileField(required=False, label="Banner image")
    image = forms.ModelChoiceField(
        queryset=SignatureAsset.objects.filter(kind="banner"),
        required=False,
        widget=forms.HiddenInput,
        label="",
    )
    starts_at = forms.DateTimeField(
        required=False, widget=forms.DateTimeInput(attrs={"type": "datetime-local"})
    )
    ends_at = forms.DateTimeField(
        required=False, widget=forms.DateTimeInput(attrs={"type": "datetime-local"})
    )

    class Meta:
        model = SignatureBanner
        fields = [
            "name",
            "campaign",
            "alt_text",
            "link_url",
            "starts_at",
            "ends_at",
            "weight",
            "status",
            "image",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("starts_at", "ends_at"):
            if self.instance.pk and self.instance.__dict__.get(name):
                self.fields[name].initial = timezone.localtime(self.instance.__dict__[name]).strftime(
                    "%Y-%m-%dT%H:%M"
                )
        self.fields["weight"].help_text = "Higher weight is shown more often when several campaigns are live."

    def clean_link_url(self):
        value = (self.cleaned_data.get("link_url") or "").strip()
        if not value:
            return ""
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise forms.ValidationError("Use a full https:// link.")
        return value

    def clean(self):
        cleaned = super().clean()
        starts, ends = cleaned.get("starts_at"), cleaned.get("ends_at")
        if starts and ends and ends <= starts:
            self.add_error("ends_at", "The end must be after the start.")
        if not self.instance.pk and not cleaned.get("image_upload") and not cleaned.get("image"):
            self.add_error("image_upload", "Upload the banner image.")
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        upload = self.cleaned_data.get("image_upload")
        if upload:
            instance.image = _upload_asset(upload, kind="banner", user_id=getattr(self, "user_id", None))
        elif self.cleaned_data.get("image"):
            instance.image = self.cleaned_data["image"]
        if commit:
            instance.save()
        return instance


class EmployeeSignatureForm(SignatureFormMixin, forms.ModelForm):
    avatar_upload = forms.FileField(required=False, label="Profile photo")
    employee = forms.ModelChoiceField(queryset=Employee.objects.none(), label="Employee")
    template = forms.ModelChoiceField(
        queryset=SignatureTemplate.objects.none(), required=False, label="Signature template"
    )
    banner = forms.ModelChoiceField(
        queryset=SignatureBanner.objects.none(), required=False, label="Campaign banner"
    )
    card_accent = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"type": "color"}),
        label="Card accent",
    )
    card_background = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"type": "color"}),
        label="Card background",
    )
    card_text = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"type": "color"}),
        label="Card text",
    )

    class Meta:
        model = EmployeeSignature
        fields = [
            "employee",
            "template",
            "banner",
            "display_name",
            "job_title",
            "email",
            "phone",
            "website",
            "calendar_url",
            "pronouns",
            "tagline",
            "public_enabled",
            "reveal_mode",
            "card_headline",
            "card_bio",
            "card_accent",
            "card_background",
            "card_text",
            "signature_status",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        taken = EmployeeSignature.objects.values_list("employee_id", flat=True)
        if self.instance.pk:
            taken = EmployeeSignature.objects.exclude(pk=self.instance.pk).values_list(
                "employee_id", flat=True
            )
        self.fields["employee"].queryset = Employee.objects.filter(
            status="active"
        ).exclude(pk__in=list(taken)).order_by("first_name", "last_name")
        if self.instance.pk:
            self.fields["employee"].initial = self.instance.employee
        self.fields["template"].queryset = SignatureTemplate.objects.filter(
            status="active"
        )
        self.fields["banner"].queryset = SignatureBanner.objects.filter(status="active")
        self.fields["banner"].empty_label = "Rotate live campaigns"
        self.fields["template"].empty_label = "Workspace default"
        if not self.instance.pk:
            values = get_company_settings()
            self.fields["reveal_mode"].initial = (
                "tap_turnstile"
                if values.get("turnstile_site_key") and values.get("turnstile_secret_key")
                else "tap"
            )
        for name in ("card_accent", "card_background", "card_text"):
            if self.instance.pk:
                self.fields[name].initial = getattr(self.instance, name) or "#0F172A"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("reveal_mode") == "tap_turnstile":
            values = get_company_settings()
            if not values.get("turnstile_site_key") or not values.get("turnstile_secret_key"):
                self.add_error(
                    "reveal_mode",
                    "Configure Turnstile in Signatures → Settings before requiring a human check.",
                )
        if cleaned.get("employee") is None and not self.instance.pk:
            self.add_error("employee", "Choose an employee.")
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        if instance.employee_id and not instance.user_id:
            match = instance.employee
            from apps.core.models import User

            instance.user_id = (
                User.objects.filter(email__iexact=match.email).values_list("id", flat=True).first()
            )
        upload = self.cleaned_data.get("avatar_upload")
        if upload:
            instance.avatar = _upload_asset(
                upload, kind="avatar", user_id=getattr(self, "user_id", None)
            )
        if commit:
            instance.save()
        return instance


class BulkAssignForm(SignatureFormMixin, forms.Form):
    employees = forms.ModelMultipleChoiceField(
        queryset=Employee.objects.none(),
        widget=forms.SelectMultiple(attrs={"size": 14}),
        label="Employees",
        help_text="Hold Ctrl or Cmd to choose more than one person.",
    )
    template = forms.ModelChoiceField(
        queryset=SignatureTemplate.objects.none(), required=False, label="Signature template"
    )
    banner = forms.ModelChoiceField(
        queryset=SignatureBanner.objects.none(), required=False, label="Campaign banner"
    )
    activate = forms.BooleanField(required=False, initial=True, label="Activate signatures")
    create_cards = forms.BooleanField(
        required=False, initial=True, label="Publish digital cards"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employees"].queryset = Employee.objects.filter(status="active").order_by(
            "first_name", "last_name"
        )
        self.fields["template"].queryset = SignatureTemplate.objects.filter(status="active")
        self.fields["banner"].queryset = SignatureBanner.objects.filter(status="active")
        self.fields["template"].empty_label = "Workspace default"
        self.fields["banner"].empty_label = "Rotate live campaigns"


class IntegrationForm(SignatureFormMixin, forms.ModelForm):
    client_secret = forms.CharField(
        required=False,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}),
        label="Client secret",
        help_text="Leave blank to keep the secret already stored.",
    )
    refresh_token = forms.CharField(required=False, widget=forms.HiddenInput)
    bridge_secret = forms.CharField(
        required=False,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}),
        label="Bridge secret",
        help_text="Shared secret used to sign bridge requests. Leave blank to keep the stored value.",
    )
    scope = forms.CharField(required=False, label="OAuth scope")

    class Meta:
        model = SignatureIntegration
        fields = [
            "display_name",
            "client_id",
            "directory_id",
            "scope",
            "auto_deploy",
            "graph_signature_path",
            "bridge_url",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        provider = getattr(self.instance, "provider", "")
        self.fields["scope"].initial = self.instance.scope or (
            GOOGLE_SCOPE if provider == "google" else MICROSOFT_SCOPE
        )
        self.fields["display_name"].initial = self.instance.display_name or (
            "Google Workspace mailbox" if provider == "google" else "Microsoft 365 mailbox"
        )
        if provider == "google":
            self.fields["directory_id"].label = "Directory / customer ID (optional)"
            self.fields["graph_signature_path"].widget = forms.HiddenInput()
            self.fields["bridge_url"].widget = forms.HiddenInput()
        else:
            self.fields["directory_id"].label = "Microsoft tenant (directory) ID"
            self.fields["directory_id"].help_text = "Use common for multi-tenant consent."
            self.fields["graph_signature_path"].help_text = (
                "Only for tenants with a Graph mailbox-signature API profile. "
                "Microsoft's public Graph does not expose signature writes yet."
            )
            self.fields["bridge_url"].help_text = (
                "Recommended Microsoft route: an HTTPS bridge that applies the signature with "
                "Exchange mailbox configuration."
            )

    def clean_scope(self):
        provider = self.instance.provider
        value = (self.cleaned_data.get("scope") or "").strip()
        if not value:
            return GOOGLE_SCOPE if provider == "google" else MICROSOFT_SCOPE
        scopes = value.split()
        allowed = SAFE_PROVIDER_SCOPES.get(provider, set())
        unknown = [scope for scope in scopes if scope not in allowed]
        if unknown:
            raise forms.ValidationError(
                "Use only the least-privilege mailbox settings scope for this provider."
            )
        required = REQUIRED_PROVIDER_SCOPE.get(provider)
        if required and required not in scopes:
            raise forms.ValidationError(
                f"Include {required} so signatures can be published."
            )
        return " ".join(scopes)

    def clean_bridge_url(self):
        value = (self.cleaned_data.get("bridge_url") or "").strip()
        if not value:
            return ""
        parsed = urlparse(value)
        if parsed.scheme not in {"https", "http"} or not parsed.netloc:
            raise forms.ValidationError("Enter a full URL.")
        return value

    def clean_graph_signature_path(self):
        value = (self.cleaned_data.get("graph_signature_path") or "").strip()
        if value and not re.fullmatch(r"/?[A-Za-z0-9_\-./{}$?=&]+", value):
            raise forms.ValidationError("Enter a Graph path such as /me/mailboxSettings.")
        return value

    def save(self, commit=True):
        instance = super().save(commit=False)
        secret = self.cleaned_data.get("client_secret")
        if secret:
            instance.store_secret("client_secret", secret)
        bridge_secret = self.cleaned_data.get("bridge_secret")
        if bridge_secret:
            instance.store_secret("bridge_secret", bridge_secret)
        if commit:
            instance.save()
        return instance


class PublicCardSettingsForm(SignatureFormMixin, forms.Form):
    signature_public_base_url = forms.URLField(
        required=False,
        label="Public base URL",
        help_text="Absolute URL used in signatures, QR codes and wallet passes.",
    )
    turnstile_site_key = forms.CharField(required=False, label="Turnstile site key")
    turnstile_secret_key = forms.CharField(
        required=False,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}),
        label="Turnstile secret key",
        help_text="Stored encrypted. Leave blank to keep the current secret.",
    )
    signature_disclaimer = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        label="Signature disclaimer",
        help_text="Optional legal footer added by templates that use {{ disclaimer }}.",
    )

    def __init__(self, *args, initial_settings=None, **kwargs):
        settings = initial_settings or {}
        initial = {
            "signature_public_base_url": settings.get("signature_public_base_url", ""),
            "turnstile_site_key": settings.get("turnstile_site_key", ""),
            "signature_disclaimer": settings.get("signature_disclaimer", ""),
        }
        super().__init__(*args, initial=initial, **kwargs)

    def clean_signature_public_base_url(self):
        value = (self.cleaned_data.get("signature_public_base_url") or "").strip().rstrip("/")
        if not value:
            return ""
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise forms.ValidationError("Enter the full public URL, including https://.")
        return value

    def save(self):
        values = {
            "signature_public_base_url": self.cleaned_data.get("signature_public_base_url") or "",
            "turnstile_site_key": self.cleaned_data.get("turnstile_site_key") or "",
            "signature_disclaimer": self.cleaned_data.get("signature_disclaimer") or "",
        }
        secret = self.cleaned_data.get("turnstile_secret_key")
        if secret:
            values["turnstile_secret_key"] = encrypt_secret(secret)
        save_company_settings(values)


class AppleWalletForm(SignatureFormMixin, forms.Form):
    apple_wallet_team_id = forms.CharField(required=False, label="Team ID")
    apple_wallet_pass_type_id = forms.CharField(required=False, label="Pass Type ID")
    apple_wallet_certificate_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}),
        label="Certificate password",
    )
    certificate_file = forms.FileField(
        required=False,
        label="Pass Type ID certificate (.p12)",
        help_text="Leave blank to keep the stored certificate.",
    )
    wwdr_file = forms.FileField(
        required=False,
        label="Apple WWDR certificate",
        help_text="The .cer or .pem intermediate. Leave blank to keep the stored chain.",
    )

    def __init__(self, *args, initial_settings=None, **kwargs):
        self.settings = initial_settings or {}
        initial = {
            "apple_wallet_team_id": self.settings.get("apple_wallet_team_id", ""),
            "apple_wallet_pass_type_id": self.settings.get("apple_wallet_pass_type_id", ""),
        }
        super().__init__(*args, initial=initial, **kwargs)

    def _certificate_bytes(self, upload: UploadedFile) -> bytes:
        if upload.size > 200_000:
            raise forms.ValidationError("Certificate files must be smaller than 200 KB.")
        return upload.read()

    def clean(self):
        cleaned = super().clean()
        certificate = cleaned.get("certificate_file")
        password = cleaned.get("apple_wallet_certificate_password") or ""
        if certificate:
            raw = self._certificate_bytes(certificate)
            try:
                from cryptography.hazmat.primitives.serialization import pkcs12

                pkcs12.load_key_and_certificates(raw, password.encode() if password else None)
            except Exception as exc:
                self.add_error("certificate_file", f"The .p12 could not be opened: {exc}")
        if cleaned.get("wwdr_file"):
            raw = self._certificate_bytes(cleaned["wwdr_file"])
            try:
                from cryptography import x509

                if b"-----BEGIN" in raw:
                    x509.load_pem_x509_certificate(raw)
                else:
                    x509.load_der_x509_certificate(raw)
            except Exception as exc:
                self.add_error("wwdr_file", f"The WWDR certificate could not be read: {exc}")
        return cleaned

    def save(self):
        values = {
            "apple_wallet_team_id": self.cleaned_data.get("apple_wallet_team_id") or "",
            "apple_wallet_pass_type_id": self.cleaned_data.get("apple_wallet_pass_type_id") or "",
        }
        if self.cleaned_data.get("apple_wallet_certificate_password"):
            values["apple_wallet_certificate_password"] = encrypt_secret(
                self.cleaned_data["apple_wallet_certificate_password"]
            )
        if self.cleaned_data.get("certificate_file"):
            raw = self._certificate_bytes(self.cleaned_data["certificate_file"])
            values["apple_wallet_certificate"] = encrypt_secret(base64.b64encode(raw).decode())
        if self.cleaned_data.get("wwdr_file"):
            raw = self._certificate_bytes(self.cleaned_data["wwdr_file"])
            values["apple_wallet_wwdr_certificate"] = encrypt_secret(base64.b64encode(raw).decode())
        save_company_settings(values)


class GoogleWalletForm(SignatureFormMixin, forms.Form):
    google_wallet_issuer_id = forms.CharField(required=False, label="Issuer ID")
    google_wallet_service_email = forms.EmailField(required=False, label="Service account email")
    google_wallet_private_key = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={"rows": 5, "autocomplete": "off", "spellcheck": "false"}
        ),
        label="Service account private key (PEM)",
        help_text="Paste the private key once. It is encrypted and never shown again.",
    )
    google_wallet_class_suffix = forms.CharField(required=False, label="Class suffix")

    def __init__(self, *args, initial_settings=None, **kwargs):
        settings = initial_settings or {}
        initial = {
            "google_wallet_issuer_id": settings.get("google_wallet_issuer_id", ""),
            "google_wallet_service_email": settings.get("google_wallet_service_email", ""),
            "google_wallet_class_suffix": settings.get("google_wallet_class_suffix", "")
            or "sora_card",
        }
        super().__init__(*args, initial=initial, **kwargs)

    def clean_google_wallet_class_suffix(self):
        value = (self.cleaned_data.get("google_wallet_class_suffix") or "sora_card").strip()
        if not re.fullmatch(r"[A-Za-z0-9_]{1,60}", value):
            raise forms.ValidationError("Use letters, numbers and underscores only.")
        return value

    def clean_google_wallet_private_key(self):
        value = (self.cleaned_data.get("google_wallet_private_key") or "").strip()
        if not value:
            return ""
        try:
            from cryptography.hazmat.primitives import serialization

            serialization.load_pem_private_key(value.encode(), password=None)
        except Exception as exc:
            raise forms.ValidationError(f"That private key could not be read: {exc}") from exc
        return value

    def save(self):
        values = {
            "google_wallet_issuer_id": self.cleaned_data.get("google_wallet_issuer_id") or "",
            "google_wallet_service_email": self.cleaned_data.get("google_wallet_service_email") or "",
            "google_wallet_class_suffix": self.cleaned_data.get("google_wallet_class_suffix")
            or "sora_card",
        }
        if self.cleaned_data.get("google_wallet_private_key"):
            values["google_wallet_private_key"] = encrypt_secret(
                self.cleaned_data["google_wallet_private_key"]
            )
        save_company_settings(values)


class WalletDesignForm(SignatureFormMixin, forms.ModelForm):
    logo_upload = forms.FileField(required=False, label="Logo")
    extra_fields = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 5, "class": "code-editor", "spellcheck": "false"}),
        label="Extra pass configuration (JSON)",
        help_text='Optional keys: back_note, privacy_url, labels: {"job_title": "Role"}.',
    )
    background_color = forms.CharField(
        required=False, widget=forms.TextInput(attrs={"type": "color"})
    )
    foreground_color = forms.CharField(
        required=False, widget=forms.TextInput(attrs={"type": "color"})
    )
    label_color = forms.CharField(
        required=False, widget=forms.TextInput(attrs={"type": "color"})
    )

    class Meta:
        model = WalletDesign
        fields = [
            "name",
            "platform",
            "style",
            "logo_text",
            "organization_name",
            "description",
            "background_color",
            "foreground_color",
            "label_color",
            "is_default",
            "status",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["extra_fields"].initial = json.dumps(self.instance.fields or {}, indent=2)
        for name in ("background_color", "foreground_color", "label_color"):
            self.fields[name].initial = getattr(self.instance, name)

    def clean_extra_fields(self):
        value = (self.cleaned_data.get("extra_fields") or "").strip()
        if not value:
            return {}
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as exc:
            raise forms.ValidationError(f"Invalid JSON: {exc.msg}.") from exc
        if not isinstance(parsed, dict):
            raise forms.ValidationError("Use a JSON object.")
        if len(json.dumps(parsed)) > 8000:
            raise forms.ValidationError("Pass configuration is too large.")
        return parsed

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.fields = self.cleaned_data.get("extra_fields") or {}
        if not instance.background_color:
            instance.background_color = "#0F172A"
        if not instance.foreground_color:
            instance.foreground_color = "#FFFFFF"
        if not instance.label_color:
            instance.label_color = "#126EF5"
        upload = self.cleaned_data.get("logo_upload")
        if upload:
            instance.logo = _upload_asset(
                upload, kind="wallet", user_id=getattr(self, "user_id", None)
            )
        if commit:
            instance.save()
        return instance
