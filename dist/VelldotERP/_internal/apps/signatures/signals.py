"""Keep published signatures in step with the HR employee record."""

from __future__ import annotations

import logging

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from apps.core.models import Employee
from apps.signatures.services import employee_changed

logger = logging.getLogger(__name__)

TRACKED_FIELDS = (
    "first_name",
    "last_name",
    "email",
    "phone",
    "job_title",
    "department_id",
    "position_id",
    "status",
    "employment_status",
)


@receiver(pre_save, sender=Employee)
def capture_employee_state(sender, instance, **kwargs):
    if not instance.pk:
        instance._sora_signature_previous = None
        return
    instance._sora_signature_previous = (
        Employee.objects.filter(pk=instance.pk)
        .values(*TRACKED_FIELDS)
        .first()
    )


@receiver(post_save, sender=Employee)
def sync_employee_signature(sender, instance, created, **kwargs):
    if created:
        return
    previous = getattr(instance, "_sora_signature_previous", None)
    if previous is None:
        return
    try:
        employee_changed(instance, previous)
    except Exception:
        logger.exception("Could not queue signature refresh for employee %s", instance.pk)
