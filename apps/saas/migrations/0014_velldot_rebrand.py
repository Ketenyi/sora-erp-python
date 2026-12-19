"""Rebrand the default platform identity and theme as Velldot."""

from django.db import migrations, models


OLD_BRAND = "#FFD700"
NEW_BRAND = "#126EF5"


def rebrand_platform(apps, schema_editor):
    PlatformSetting = apps.get_model("saas", "PlatformSetting")
    SaasModule = apps.get_model("saas", "SaasModule")
    Tenant = apps.get_model("saas", "Tenant")
    CompanySetting = apps.get_model("core", "CompanySetting")

    PlatformSetting.objects.filter(key="platform_name", value="SORA ERP").update(
        value="Velldot ERP"
    )
    PlatformSetting.objects.filter(key="brand_primary_color", value=OLD_BRAND).update(
        value=NEW_BRAND
    )
    PlatformSetting.objects.filter(
        key="legal_footer", value="SORA ERP is operated by Overdott. All rights reserved."
    ).update(value="Velldot ERP is operated by Overdott. All rights reserved.")
    PlatformSetting.objects.filter(
        key="site_meta_description",
        value="SORA ERP runs projects, finance, procurement, HR, inventory, sales and support in one modular platform.",
    ).update(
        value="Velldot ERP brings projects, finance, procurement, HR, inventory, sales and support together in one modular business platform."
    )
    PlatformSetting.objects.filter(
        key="site_brand_subtitle", value="Modular business cloud"
    ).update(value="Business cloud")

    for module in SaasModule.objects.filter(brand_name__startswith="SORA ").iterator():
        module.brand_name = "Velldot " + module.brand_name[5:]
        module.save(update_fields=["brand_name"])
    Tenant.objects.filter(primary_color=OLD_BRAND).update(primary_color=NEW_BRAND)
    CompanySetting.objects.filter(
        setting_key="company_name", setting_value="SORA ERP", tenant__isnull=True
    ).update(setting_value="Velldot ERP")


class Migration(migrations.Migration):
    dependencies = [
        ("saas", "0013_seed_domain_settings"),
        ("core", "0017_velldot_brand_defaults"),
    ]

    operations = [
        migrations.AlterField(
            model_name="tenant",
            name="primary_color",
            field=models.CharField(blank=True, default="#126EF5", max_length=20),
        ),
        migrations.RunPython(rebrand_platform, migrations.RunPython.noop),
    ]
