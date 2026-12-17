"""Seed the SORA Cloud catalogue without creating workspaces or administrators."""

from django.db import migrations

from apps.saas.catalog import MODULE_SEED, PLAN_SEED, PLATFORM_SETTING_SEED


def seed_control_plane(apps, schema_editor):
    SaasModule = apps.get_model("saas", "SaasModule")
    SaasPlan = apps.get_model("saas", "SaasPlan")
    PlatformSetting = apps.get_model("saas", "PlatformSetting")

    for item in MODULE_SEED:
        SaasModule.objects.get_or_create(
            code=item["code"],
            defaults={
                "name": item["name"],
                "brand_name": item.get("brand_name", ""),
                "description": item.get("description", ""),
                "icon": item.get("icon", "cube"),
                "nav_key": item.get("nav_key", ""),
                "landing_route": item.get("landing_route", ""),
                "route_prefixes": item.get("route_prefixes", []),
                "monthly_price": item.get("monthly_price", "0.00"),
                "is_available": item.get("is_available", True),
                "sort_order": item.get("sort_order", 0),
            },
        )

    for item in PLAN_SEED:
        SaasPlan.objects.get_or_create(
            code=item["code"],
            defaults={
                "name": item["name"],
                "tagline": item.get("tagline", ""),
                "description": item.get("description", ""),
                "monthly_price": item.get("monthly_price", "0.00"),
                "yearly_price": item.get("yearly_price", "0.00"),
                "max_users": item.get("max_users", 10),
                "included_modules": item.get("included_modules", []),
                "features": item.get("features", []),
                "sort_order": item.get("sort_order", 0),
            },
        )

    for key, value, value_type, group, label, help_text, sort_order in PLATFORM_SETTING_SEED:
        PlatformSetting.objects.get_or_create(
            key=key,
            defaults={
                "value": value,
                "value_type": value_type,
                "group": group,
                "label": label,
                "help_text": help_text,
                "sort_order": sort_order,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("saas", "0001_initial"),
        ("core", "0003_user_is_platform_admin"),
    ]

    operations = [
        migrations.RunPython(seed_control_plane, migrations.RunPython.noop),
    ]
