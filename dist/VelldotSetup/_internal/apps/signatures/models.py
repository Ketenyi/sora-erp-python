"""Database model for signatures, public cards and wallet passes.

Every visual choice is a column: colours, copy, campaign banners, pass fields
and provider credentials. Operators edit the records from the workspace UI, so
a deployment never requires a code change or template rebuild.
"""

from __future__ import annotations

import secrets
from urllib.parse import urlparse

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.core.crypto import decrypt_secret, encrypt_secret
from apps.core.tenancy import TenantScopedModel


def new_public_token() -> str:
    return secrets.token_urlsafe(32)


def new_serial() -> str:
    return secrets.token_urlsafe(24).replace("-", "").replace("_", "")[:32]


def _hex(value: str, fallback: str) -> str:
    candidate = (value or "").strip()
    if len(candidate) == 7 and candidate.startswith("#"):
        try:
            int(candidate[1:], 16)
            return candidate.upper()
        except ValueError:
            pass
    return fallback


class SignatureAsset(TenantScopedModel):
    """A privately stored image that may be served to mail clients by token."""

    KIND_CHOICES = [
        ("logo", "Logo"),
        ("banner", "Banner"),
        ("avatar", "Profile photo"),
        ("wallet", "Wallet artwork"),
    ]

    kind = models.CharField(max_length=12, choices=KIND_CHOICES, default="logo")
    file_path = models.CharField(max_length=500)
    original_name = models.CharField(max_length=255, blank=True)
    content_type = models.CharField(max_length=100, blank=True)
    byte_size = models.PositiveIntegerField(default=0)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    public_token = models.CharField(
        max_length=64, unique=True, db_index=True, default=new_public_token, editable=False
    )
    created_by = models.IntegerField(null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "signature_assets"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.original_name or f"Asset {self.pk}"

    @property
    def filename(self) -> str:
        return (self.file_path or "").rsplit("/", 1)[-1]


class SignatureBanner(TenantScopedModel):
    """A time-boxed campaign strip rendered under the signature."""

    STATUS_CHOICES = [
        ("active", "Active"),
        ("paused", "Paused"),
        ("archived", "Archived"),
    ]

    name = models.CharField(max_length=150)
    campaign = models.CharField(max_length=120, blank=True)
    image = models.ForeignKey(
        SignatureAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name="banners"
    )
    alt_text = models.CharField(max_length=255, blank=True)
    link_url = models.URLField(max_length=500, blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    weight = models.PositiveSmallIntegerField(default=10)
    status = models.CharField(max_length=8, choices=STATUS_CHOICES, default="active", db_index=True)
    click_count = models.PositiveIntegerField(default=0)
    impression_count = models.PositiveIntegerField(default=0)
    created_by = models.IntegerField(null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "signature_banners"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.name

    def clean(self):
        if self.link_url:
            parsed = urlparse(self.link_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValidationError({"link_url": "Use a full http:// or https:// link."})
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "The end date must be after the start date."})

    def live(self, at=None) -> bool:
        at = at or timezone.now()
        if self.status != "active":
            return False
        if self.starts_at and self.starts_at > at:
            return False
        if self.ends_at and self.ends_at < at:
            return False
        return True


class SignatureTemplate(TenantScopedModel):
    """A stored signature layout. The version increments on every save."""

    LAYOUT_CHOICES = [
        ("modern", "Modern"),
        ("classic", "Classic"),
        ("compact", "Compact"),
        ("editorial", "Editorial"),
    ]
    STATUS_CHOICES = [
        ("active", "Active"),
        ("draft", "Draft"),
        ("archived", "Archived"),
    ]

    name = models.CharField(max_length=150)
    description = models.CharField(max_length=255, blank=True)
    layout = models.CharField(max_length=12, choices=LAYOUT_CHOICES, default="modern")
    html_template = models.TextField()
    text_template = models.TextField(blank=True)
    accent_color = models.CharField(max_length=7, default="#126EF5")
    ink_color = models.CharField(max_length=7, default="#111827")
    background_color = models.CharField(max_length=7, default="#FFFFFF")
    font_family = models.CharField(
        max_length=120, default="Arial, Helvetica, sans-serif"
    )
    logo = models.ForeignKey(
        SignatureAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name="templates"
    )
    default_banner = models.ForeignKey(
        SignatureBanner,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="templates",
    )
    version = models.PositiveIntegerField(default=1)
    is_default = models.BooleanField(default=False, db_index=True)
    status = models.CharField(
        max_length=8, choices=STATUS_CHOICES, default="active", db_index=True
    )
    created_by = models.IntegerField(null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "signature_templates"
        unique_together = (("tenant", "name"),)
        ordering = ["-is_default", "name"]

    def __str__(self):
        return self.name

    def clean(self):
        if self.font_family and any(
            token in self.font_family.lower()
            for token in ("<", ">", "expression(", "url(", "javascript:")
        ):
            raise ValidationError({"font_family": "Enter a plain CSS font stack."})

    def save(self, *args, **kwargs):
        if self.pk:
            self.version = (self.version or 0) + 1
        self.accent_color = _hex(self.accent_color, "#126EF5")
        self.ink_color = _hex(self.ink_color, "#111827")
        self.background_color = _hex(self.background_color, "#FFFFFF")
        self.updated_at = timezone.now()
        super().save(*args, **kwargs)
        if self.is_default:
            (
                SignatureTemplate.objects.filter(is_default=True)
                .exclude(pk=self.pk)
                .update(is_default=False)
            )


class SignatureIntegration(TenantScopedModel):
    """A delegated mailbox connection used to publish signatures."""

    PROVIDER_CHOICES = [
        ("microsoft", "Microsoft 365"),
        ("google", "Google Workspace"),
    ]
    STATUS_CHOICES = [
        ("disconnected", "Not connected"),
        ("connected", "Connected"),
        ("error", "Needs attention"),
    ]

    provider = models.CharField(max_length=16, choices=PROVIDER_CHOICES)
    display_name = models.CharField(max_length=150, blank=True)
    client_id = models.CharField(max_length=255, blank=True)
    directory_id = models.CharField(max_length=255, blank=True)
    client_secret = models.TextField(blank=True)
    refresh_token = models.TextField(blank=True)
    account_email = models.CharField(max_length=255, blank=True)
    scope = models.TextField(blank=True)
    graph_signature_path = models.CharField(max_length=255, blank=True)
    bridge_url = models.URLField(max_length=500, blank=True)
    bridge_secret = models.TextField(blank=True)
    auto_deploy = models.BooleanField(default=False)
    status = models.CharField(
        max_length=12, choices=STATUS_CHOICES, default="disconnected", db_index=True
    )
    last_error = models.TextField(blank=True)
    last_connected_at = models.DateTimeField(null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    created_by = models.IntegerField(null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "signature_integrations"
        unique_together = (("tenant", "provider"),)
        ordering = ["provider"]

    def __str__(self):
        return self.display_name or self.get_provider_display()

    @property
    def encrypted_client_secret(self) -> str:
        return self.client_secret

    @property
    def client_secret_plain(self) -> str:
        return decrypt_secret(self.client_secret)

    @property
    def refresh_token_plain(self) -> str:
        return decrypt_secret(self.refresh_token)

    @property
    def bridge_secret_plain(self) -> str:
        return decrypt_secret(self.bridge_secret)

    def store_secret(self, field_name: str, value: str) -> None:
        setattr(self, field_name, encrypt_secret(value) if value else "")

    @property
    def is_connected(self) -> bool:
        return self.status == "connected" and bool(self.refresh_token_plain)

    def mark_error(self, message: str) -> None:
        self.status = "error"
        self.last_error = (message or "")[:4000]
        self.updated_at = timezone.now()
        self.save(update_fields=["status", "last_error", "updated_at"])


class WalletDesign(TenantScopedModel):
    """The visual definition of an Apple or Google wallet pass."""

    PLATFORM_CHOICES = [("apple", "Apple Wallet"), ("google", "Google Wallet")]
    STYLE_CHOICES = [
        ("storeCard", "Membership card"),
        ("generic", "Generic pass"),
        ("eventTicket", "Event ticket"),
    ]

    name = models.CharField(max_length=150)
    platform = models.CharField(max_length=10, choices=PLATFORM_CHOICES)
    style = models.CharField(max_length=16, choices=STYLE_CHOICES, default="storeCard")
    logo_text = models.CharField(max_length=80, blank=True)
    organization_name = models.CharField(max_length=150, blank=True)
    description = models.CharField(max_length=255, blank=True)
    background_color = models.CharField(max_length=7, default="#0F172A")
    foreground_color = models.CharField(max_length=7, default="#FFFFFF")
    label_color = models.CharField(max_length=7, default="#126EF5")
    logo = models.ForeignKey(
        SignatureAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name="wallet_designs"
    )
    fields = models.JSONField(default=dict, blank=True)
    is_default = models.BooleanField(default=False, db_index=True)
    status = models.CharField(
        max_length=8,
        choices=[("active", "Active"), ("draft", "Draft")],
        default="active",
        db_index=True,
    )
    created_by = models.IntegerField(null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "signature_wallet_designs"
        ordering = ["platform", "-is_default", "name"]

    def __str__(self):
        return f"{self.name} ({self.get_platform_display()})"

    def clean(self):
        if not isinstance(self.fields, dict):
            raise ValidationError({"fields": "Extra pass fields must be a JSON object."})
        for key in self.fields:
            if not str(key).replace("_", "").isalnum():
                raise ValidationError({"fields": "Field keys may contain letters, numbers and underscores."})

    def save(self, *args, **kwargs):
        self.background_color = _hex(self.background_color, "#0F172A")
        self.foreground_color = _hex(self.foreground_color, "#FFFFFF")
        self.label_color = _hex(self.label_color, "#126EF5")
        self.updated_at = timezone.now()
        super().save(*args, **kwargs)
        if self.is_default:
            (
                WalletDesign.objects.filter(platform=self.platform, is_default=True)
                .exclude(pk=self.pk)
                .update(is_default=False)
            )


class EmployeeSignature(TenantScopedModel):
    """An employee's published signature and public digital business card."""

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("active", "Active"),
        ("disabled", "Disabled"),
    ]
    SYNC_CHOICES = [
        ("pending", "Not deployed"),
        ("synced", "In sync"),
        ("stale", "Update queued"),
        ("manual", "Manual install"),
        ("failed", "Deployment failed"),
    ]
    REVEAL_CHOICES = [
        ("tap", "Tap to reveal"),
        ("tap_turnstile", "Tap with human check"),
    ]

    employee = models.ForeignKey(
        "core.Employee", on_delete=models.CASCADE, related_name="signatures"
    )
    user_id = models.IntegerField(null=True, blank=True, db_index=True)
    template = models.ForeignKey(
        SignatureTemplate, null=True, blank=True, on_delete=models.SET_NULL, related_name="assignments"
    )
    banner = models.ForeignKey(
        SignatureBanner, null=True, blank=True, on_delete=models.SET_NULL, related_name="assignments"
    )
    display_name = models.CharField(max_length=150, blank=True)
    job_title = models.CharField(max_length=150, blank=True)
    email = models.EmailField(max_length=255, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    website = models.URLField(max_length=500, blank=True)
    calendar_url = models.URLField(max_length=500, blank=True)
    pronouns = models.CharField(max_length=40, blank=True)
    tagline = models.CharField(max_length=255, blank=True)

    public_token = models.CharField(
        max_length=64, unique=True, db_index=True, default=new_public_token, editable=False
    )
    public_enabled = models.BooleanField(default=True, db_index=True)
    reveal_mode = models.CharField(max_length=16, choices=REVEAL_CHOICES, default="tap")
    card_headline = models.CharField(max_length=255, blank=True)
    card_bio = models.TextField(blank=True)
    card_accent = models.CharField(max_length=7, blank=True)
    card_background = models.CharField(max_length=7, blank=True)
    card_text = models.CharField(max_length=7, blank=True)
    avatar = models.ForeignKey(
        SignatureAsset, null=True, blank=True, on_delete=models.SET_NULL, related_name="assignments"
    )

    signature_status = models.CharField(
        max_length=8, choices=STATUS_CHOICES, default="draft", db_index=True
    )
    sync_state = models.CharField(
        max_length=8, choices=SYNC_CHOICES, default="pending", db_index=True
    )
    sync_revision = models.PositiveIntegerField(default=1)
    deployed_version = models.PositiveIntegerField(default=0)
    content_hash = models.CharField(max_length=64, blank=True)
    last_deployed_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    created_by = models.IntegerField(null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "employee_signatures"
        unique_together = (("tenant", "employee"),)
        ordering = ["employee__first_name", "employee__last_name", "id"]
        indexes = [
            models.Index(fields=["tenant", "public_enabled", "signature_status"]),
        ]

    def __str__(self):
        return f"{self.resolved_display_name} · {self.employee.employee_code}"

    def save(self, *args, **kwargs):
        self.updated_at = timezone.now()
        self.card_accent = _hex(self.card_accent, "")
        self.card_background = _hex(self.card_background, "")
        self.card_text = _hex(self.card_text, "")
        super().save(*args, **kwargs)

    @property
    def resolved_display_name(self) -> str:
        if self.display_name:
            return self.display_name
        return f"{self.employee.first_name or ''} {self.employee.last_name or ''}".strip() or self.employee.email

    @property
    def resolved_job_title(self) -> str:
        return self.job_title or self.employee.job_title or ""

    @property
    def resolved_email(self) -> str:
        return self.email or self.employee.email or ""

    @property
    def resolved_phone(self) -> str:
        return self.phone or self.employee.phone or ""

    @property
    def initials(self) -> str:
        parts = [part for part in self.resolved_display_name.split() if part]
        if not parts:
            return "S"
        return "".join(part[0] for part in parts[:2]).upper()

    @property
    def public_path(self) -> str:
        return f"/p/{self.public_token}"

    @property
    def card_is_live(self) -> bool:
        if not self.public_enabled:
            return False
        if self.employee.status != "active":
            return False
        if self.employee.employment_status in {"terminated", "resigned", "retired"}:
            return False
        return True


class SignatureDeployment(TenantScopedModel):
    """An auditable attempt to push a signature to a mailbox."""

    STATUS_CHOICES = [
        ("success", "Published"),
        ("failed", "Failed"),
        ("manual", "Manual hand-off"),
        ("skipped", "Skipped"),
    ]

    assignment = models.ForeignKey(
        EmployeeSignature, on_delete=models.CASCADE, related_name="deployments"
    )
    provider = models.CharField(max_length=16, blank=True)
    action = models.CharField(max_length=32, default="deploy")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, db_index=True)
    message = models.TextField(blank=True)
    response_code = models.IntegerField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(default=0)
    actor_id = models.IntegerField(null=True)
    ip_address = models.CharField(max_length=45, blank=True)
    user_agent = models.TextField(blank=True)
    template_version = models.PositiveIntegerField(default=0)
    content_hash = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "signature_deployments"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["tenant", "status", "created_at"])]

    def __str__(self):
        return f"{self.assignment_id} / {self.status}"


class SignatureSyncTask(TenantScopedModel):
    """An outbox row created when HR data or a template changes."""

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processing", "Processing"),
        ("done", "Done"),
        ("failed", "Failed"),
        ("skipped", "Skipped"),
    ]
    TRIGGER_CHOICES = [
        ("hr_change", "HR record changed"),
        ("template", "Template changed"),
        ("banner", "Banner changed"),
        ("manual", "Requested by staff"),
        ("scheduled", "Scheduled refresh"),
    ]

    assignment = models.ForeignKey(
        EmployeeSignature, on_delete=models.CASCADE, related_name="sync_tasks"
    )
    trigger = models.CharField(max_length=16, choices=TRIGGER_CHOICES, default="manual")
    reason = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=10, choices=STATUS_CHOICES, default="pending", db_index=True
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    available_at = models.DateTimeField(default=timezone.now, db_index=True)
    last_error = models.TextField(blank=True)
    actor_id = models.IntegerField(null=True)
    created_at = models.DateTimeField(default=timezone.now)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "signature_sync_tasks"
        ordering = ["available_at", "id"]
        indexes = [models.Index(fields=["tenant", "status", "available_at"])]

    def __str__(self):
        return f"Sync {self.assignment_id} ({self.status})"


class PublicCardEvent(TenantScopedModel):
    """Privacy-safe anti-scraping telemetry for a public card.

    Only a salted hash of the IP address is retained; it cannot be reversed
    into a visitor identity.
    """

    EVENT_CHOICES = [
        ("view", "Card viewed"),
        ("reveal", "Contact revealed"),
        ("download", "vCard downloaded"),
        ("qr_scan", "QR scanned"),
        ("stale_qr", "Expired QR scanned"),
        ("wallet", "Wallet pass created"),
        ("banner", "Campaign banner clicked"),
        ("blocked", "Rate limited"),
        ("bot_blocked", "Verification failed"),
    ]

    assignment = models.ForeignKey(
        EmployeeSignature, on_delete=models.CASCADE, related_name="card_events"
    )
    event = models.CharField(max_length=16, choices=EVENT_CHOICES, db_index=True)
    ip_hash = models.CharField(max_length=64, blank=True, db_index=True)
    user_agent = models.CharField(max_length=255, blank=True)
    referer = models.CharField(max_length=255, blank=True)
    detail = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "signature_card_events"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["tenant", "assignment", "event", "created_at"])]

    def __str__(self):
        return f"{self.assignment_id} / {self.event}"


class WalletPass(TenantScopedModel):
    """A stable wallet pass identity for an employee."""

    PLATFORM_CHOICES = [("apple", "Apple Wallet"), ("google", "Google Wallet")]
    STATUS_CHOICES = [("active", "Active"), ("voided", "Voided")]

    assignment = models.ForeignKey(
        EmployeeSignature, on_delete=models.CASCADE, related_name="wallet_passes"
    )
    platform = models.CharField(max_length=10, choices=PLATFORM_CHOICES)
    design = models.ForeignKey(
        WalletDesign, null=True, blank=True, on_delete=models.SET_NULL, related_name="passes"
    )
    serial = models.CharField(max_length=64, unique=True, db_index=True, default=new_serial)
    auth_token = models.TextField(blank=True)
    status = models.CharField(max_length=8, choices=STATUS_CHOICES, default="active", db_index=True)
    update_tag = models.PositiveIntegerField(default=1)
    google_object_id = models.CharField(max_length=255, blank=True)
    download_count = models.PositiveIntegerField(default=0)
    last_built_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "signature_wallet_passes"
        unique_together = (("tenant", "platform", "assignment"),)
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.assignment_id} / {self.platform}"

    def rotate_auth_token(self) -> str:
        raw = secrets.token_urlsafe(32)
        self.auth_token = encrypt_secret(raw)
        self.save(update_fields=["auth_token", "updated_at"])
        return raw

    @property
    def auth_token_plain(self) -> str:
        return decrypt_secret(self.auth_token)


class WalletDeviceRegistration(TenantScopedModel):
    """An Apple Wallet device that asked to receive pass updates."""

    pass_record = models.ForeignKey(
        WalletPass, on_delete=models.CASCADE, related_name="device_registrations"
    )
    device_library_identifier = models.CharField(max_length=255, db_index=True)
    push_token = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "signature_wallet_devices"
        unique_together = (("pass_record", "device_library_identifier"),)
        ordering = ["-updated_at", "-id"]

    def __str__(self):
        return f"{self.pass_record_id} @ {self.device_library_identifier[:12]}"

    def save(self, *args, **kwargs):
        if self.push_token:
            self.push_token = encrypt_secret(self.push_token)
        super().save(*args, **kwargs)

    @property
    def push_token_plain(self) -> str:
        return decrypt_secret(self.push_token or "")
