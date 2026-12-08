from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.auth import AnyRole, DbSession
from app.models import Reservation
from app.schemas import ReservationOut

router = APIRouter(prefix="/reservations", tags=["reservations"])


@router.get("", response_model=list[ReservationOut])
def list_reservations(
    session: DbSession,
    user: AnyRole,
    status: Literal["active", "expired", "confirmed", "released"] | None = None,
    limit: int = Query(50, ge=1, le=200),
):
    now = datetime.now(UTC)
    # "expired" is not stored: it is an active reservation whose time has passed.
    statement = select(Reservation).order_by(Reservation.id.desc()).limit(limit)
    if status == "active":
        statement = statement.where(Reservation.status == "active", Reservation.expires_at > now)
    elif status == "expired":
        statement = statement.where(Reservation.status == "active", Reservation.expires_at <= now)
    elif status:
        statement = statement.where(Reservation.status == status)

    return [
        ReservationOut(
            id=r.id,
            order_id=r.order_id,
            sku=r.sku,
            quantity=r.quantity,
            status="expired" if r.status == "active" and r.expires_at <= now else r.status,
            expires_at=r.expires_at,
        )
        for r in session.scalars(statement)
    ]
