"""Shared audit trail writer for module actions."""

from __future__ import annotations

import json
import logging

from django.utils import timezone

from apps.core.models import AuditLog

logger = logging.getLogger(__name__)


def log_audit(
    action: str,
    *,
    table: str,
    record_id: int | None = None,
    user_id: int | None = None,
    old: dict | None = None,
    new: dict | None = None,
    request=None,
) -> None:
    ip_address = ""
    user_agent = ""
    if request is not None:
        ip_address = (request.META.get("REMOTE_ADDR") or "")[:45]
        user_agent = (request.META.get("HTTP_USER_AGENT") or "")[:1000]
    try:
        AuditLog.objects.create(
            user_id=user_id or 0,
            action=action[:50],
            table_name=table[:50],
            record_id=record_id,
            old_data=json.dumps(old, default=str)[:20000] if old else "",
            new_data=json.dumps(new, default=str)[:20000] if new else "",
            ip_address=ip_address or None,
            user_agent=user_agent or None,
            created_at=timezone.now(),
        )
    except Exception:
        logger.exception("Could not write audit event %s for %s", action, table)
