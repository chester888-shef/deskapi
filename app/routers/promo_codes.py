from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import IntegrityError

from app import audit
from app.auth import Channel, DbSession, Manager
from app.models import PromoCode
from app.schemas import PromoCodeCreate, PromoCodeOut

router = APIRouter(prefix="/promo-codes", tags=["promo codes"])


@router.post("", status_code=201, response_model=PromoCodeOut)
def create_promo_code(body: PromoCodeCreate, session: DbSession, user: Manager, channel: Channel):
    promo = PromoCode(**body.model_dump())
    session.add(promo)
    try:
        session.flush()
    except IntegrityError as error:
        raise HTTPException(409, f"Promo code {body.code} already exists") from error
    audit.record(
        session, user, channel, "create_promo_code", "promo_code", promo.id, code=promo.code
    )
    session.commit()
    return promo
