from django.db import migrations, models


PRIORITY_TRIAGE_DEFAULTS = {
    "critical": ("high", "high"),
    "high": ("high", "medium"),
    "medium": ("medium", "medium"),
    "low": ("low", "low"),
}


def backfill_ticket_triage(apps, schema_editor):
    SlaTicket = apps.get_model("core", "SlaTicket")
    for priority, (impact, urgency) in PRIORITY_TRIAGE_DEFAULTS.items():
        SlaTicket.objects.filter(priority=priority).update(
            impact=impact,
            urgency=urgency,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0018_alter_emailidentity_module"),
    ]

    operations = [
        migrations.AddField(
            model_name="slaticket",
            name="impact",
            field=models.CharField(
                choices=[("low", "Low"), ("medium", "Medium"), ("high", "High")],
                db_index=True,
                default="medium",
                max_length=8,
            ),
        ),
        migrations.AddField(
            model_name="slaticket",
            name="urgency",
            field=models.CharField(
                choices=[("low", "Low"), ("medium", "Medium"), ("high", "High")],
                db_index=True,
                default="medium",
                max_length=8,
            ),
        ),
        migrations.RunPython(backfill_ticket_triage, migrations.RunPython.noop),
    ]
