"""Encrypt existing control-plane credentials without exposing them to views."""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import migrations


PREFIX = "enc:v1:"


def _fernet():
    material = settings.SORA_SECRET_ENCRYPTION_KEY or settings.SECRET_KEY
    digest = hashlib.sha256(f"sora-secret-store::{material}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _encrypt(value):
    if not value or value.startswith(PREFIX):
        return value
    return PREFIX + _fernet().encrypt(value.encode()).decode()


def _decrypt(value):
    if not value or not value.startswith(PREFIX):
        return value
    try:
        return _fernet().decrypt(value[len(PREFIX):].encode()).decode()
    except (InvalidToken, ValueError):
        return ""


def encrypt_platform_secrets(apps, schema_editor):
    PlatformSetting = apps.get_model("saas", "PlatformSetting")
    rows = (
        PlatformSetting.objects.using(schema_editor.connection.alias)
        .filter(value_type="secret", value__isnull=False)
        .exclude(value="")
        .exclude(value__startswith=PREFIX)
        .order_by("pk")
    )
    for row in rows.iterator(chunk_size=500):
        PlatformSetting.objects.using(schema_editor.connection.alias).filter(pk=row.pk).update(
            value=_encrypt(row.value)
        )


def decrypt_platform_secrets(apps, schema_editor):
    PlatformSetting = apps.get_model("saas", "PlatformSetting")
    rows = (
        PlatformSetting.objects.using(schema_editor.connection.alias)
        .filter(value_type="secret", value__startswith=PREFIX)
        .order_by("pk")
    )
    for row in rows.iterator(chunk_size=500):
        PlatformSetting.objects.using(schema_editor.connection.alias).filter(pk=row.pk).update(
            value=_decrypt(row.value)
        )


class Migration(migrations.Migration):
    dependencies = [
        ("saas", "0016_edition_pricing_copy"),
    ]

    operations = [
        migrations.RunPython(encrypt_platform_secrets, decrypt_platform_secrets),
    ]
