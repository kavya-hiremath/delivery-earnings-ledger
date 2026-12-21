"""Immutable audit log service for administrative and financial events."""

import json
from typing import Any, Optional

from flask import has_request_context, request

from app.extensions import db
from app.models import AuditLog


def _serialize(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value, default=str, ensure_ascii=False)


def log_audit(
    action: str,
    entity_type: str,
    entity_id: Any,
    actor_user_id: Optional[int],
    previous_value: Any = None,
    new_value: Any = None,
    is_demo: bool = False,
) -> AuditLog:
    """Attach an AuditLog entry inside the caller's database transaction."""
    ip_addr = request.remote_addr if has_request_context() else "cli"
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        previous_value=_serialize(previous_value),
        new_value=_serialize(new_value),
        ip_address=ip_addr,
        is_demo=is_demo,
    )
    db.session.add(entry)
    return entry
