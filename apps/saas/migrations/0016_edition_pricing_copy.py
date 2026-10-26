from django.db import migrations


COPY_UPDATES = {
    "site_pricing_kicker": (
        "Straightforward pricing",
        "Edition pricing",
    ),
    "site_pricing_title": (
        "Plans that grow with you",
        "Editions that grow with your team",
    ),
    "site_pricing_lead": (
        "Every plan starts with a {trial_days}-day trial. Keep the modules you love and add more when the business needs them.",
        "Compare Velldot editions and choose the set of capabilities that fits your organization.",
    ),
    "site_pricing_page_kicker": (
        "Simple, modular pricing",
        "Velldot editions",
    ),
    "site_pricing_page_title": (
        "Pay for the modules you run.",
        "Choose the edition that fits your team.",
    ),
    "site_pricing_page_lead": (
        "Every workspace starts with a {trial_days}-day free trial. Choose a bundle or build your own mix of modules — you can add or remove capacity as the business changes.",
        "Compare edition pricing. Module capabilities are listed separately below.",
    ),
}


def update_copy(apps, schema_editor):
    PlatformSetting = apps.get_model("saas", "PlatformSetting")
    for key, (old_value, new_value) in COPY_UPDATES.items():
        PlatformSetting.objects.filter(key=key, value=old_value).update(value=new_value)


class Migration(migrations.Migration):
    dependencies = [("saas", "0015_overdott_email_defaults")]

    operations = [migrations.RunPython(update_copy, migrations.RunPython.noop)]
