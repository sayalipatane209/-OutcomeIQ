from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from app.models.models import AuditLog, Notification, User


def record_audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    user: Optional[User] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def create_notification(
    db: Session,
    title: str,
    message: str,
    category: str = "system",
    severity: str = "info",
    user_id: Optional[Any] = None,
    role_target: Optional[str] = None,
    link_url: Optional[str] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        role_target=role_target,
        title=title,
        message=message,
        category=category,
        severity=severity,
        link_url=link_url,
    )
    db.add(notif)
    return notif
