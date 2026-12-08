from sqlalchemy.orm import Session

from app.models import AuditLog, User


def record(
    session: Session, user: User, channel: str, action: str, entity: str, entity_id: int, **details
) -> None:
    """Add to the current transaction, so the action and its log commit together."""
    session.add(
        AuditLog(
            user_id=user.id,
            channel=channel,
            action=action,
            entity_type=entity,
            entity_id=entity_id,
            details=details,
        )
    )
