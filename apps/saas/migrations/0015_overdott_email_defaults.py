"""Move Velldot's default contact and sender addresses to Overdott."""

from django.db import migrations


PLATFORM_EMAILS = {
    "support_email": ("support@soraerp.com", "support@overdott.com"),
    "sales_email": ("sales@soraerp.com", "sales@overdott.com"),
    "billing_email": ("billing@soraerp.com", "billing@overdott.com"),
    "saas_from_email": ("noreply@soraerp.com", "noreply@overdott.com"),
}


def update_email_defaults(apps, schema_editor):
    PlatformSetting = apps.get_model("saas", "PlatformSetting")
    CompanySetting = apps.get_model("core", "CompanySetting")

    for key, (old_address, new_address) in PLATFORM_EMAILS.items():
        PlatformSetting.objects.filter(key=key, value=old_address).update(
            value=new_address
        )

    CompanySetting.objects.filter(
        tenant__isnull=True,
        setting_key="mail_from_address",
        setting_value="noreply@sora.com",
    ).update(setting_value="noreply@overdott.com")


class Migration(migrations.Migration):
    dependencies = [
        ("saas", "0014_velldot_rebrand"),
    ]

    operations = [
        migrations.RunPython(update_email_defaults, migrations.RunPython.noop),
    ]
