"""Audit trail helper — every significant action writes one row in the same transaction."""
from datetime import datetime, timezone
from typing import Any

from ..models import AuditLog


def log_action(
    session,
    actor_user_id: int | None,
    entity_type: str,
    action: str,
    entity_id: int | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor_user_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        details=details or {},
        ip_address=ip_address,
        created_at=datetime.now(timezone.utc),
    )
    session.add(entry)
    return entry
