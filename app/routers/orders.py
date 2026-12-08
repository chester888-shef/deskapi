from datetime import UTC, date, datetime, time, timedelta

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from app import audit, pricing, refunds
from app.auth import AnyRole, Channel, DbSession, Staff
from app.models import AuditLog, Order
from app.schemas import (
    HistoryEntry,
    OrderDetails,
    OrderPage,
    OrderSummary,
    PriceBreakdown,
    PriceLine,
    RefundCreate,
    RefundResultOut,
)

router = APIRouter(prefix="/orders", tags=["orders"])


def day_range(date_from: date | None, date_to: date | None) -> list:
    """Both dates are inclusive UTC days."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    filters = []
    if date_from:
        filters.append(Order.created_at >= datetime.combine(date_from, time.min, UTC))
    if date_to:
        end = datetime.combine(date_to + timedelta(days=1), time.min, UTC)
        filters.append(Order.created_at < end)
    return filters


def load_order(session, order_id: int) -> Order:
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "Order not found")
    return order


@router.get("", response_model=OrderPage)
def search_orders(
    session: DbSession,
    user: AnyRole,
    email: str | None = None,
    order_number: str | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    filters = day_range(date_from, date_to)
    if email:
        filters.append(func.lower(Order.customer_email) == email.lower())
    if order_number:
        filters.append(Order.number == order_number)
    if status:
        filters.append(Order.status == status)
    total = session.scalar(select(func.count()).select_from(Order).where(*filters))
    rows = session.scalars(
        select(Order)
        .where(*filters)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [OrderSummary.model_validate(row) for row in rows]
    return OrderPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/{order_id}", response_model=OrderDetails)
def get_order(order_id: int, session: DbSession, user: AnyRole):
    details = OrderDetails.model_validate(load_order(session, order_id))
    history = session.scalars(
        select(AuditLog)
        .where(AuditLog.entity_type == "order", AuditLog.entity_id == order_id)
        .order_by(AuditLog.id)
    )
    details.history = [HistoryEntry.model_validate(entry) for entry in history]
    return details


@router.get("/{order_id}/price", response_model=PriceBreakdown)
def explain_price(order_id: int, session: DbSession, user: AnyRole):
    order = load_order(session, order_id)
    lines = [
        PriceLine(
            item_id=i.id,
            name=i.name,
            quantity=i.quantity,
            unit_price_cents=i.unit_price_cents,
            gross_cents=i.quantity * i.unit_price_cents,
            discount_cents=i.discount_cents,
            net_cents=i.net_cents,
        )
        for i in order.items
    ]
    return PriceBreakdown(
        order_id=order.id,
        lines=lines,
        subtotal_cents=order.subtotal_cents,
        promo_code=order.promo_code.code if order.promo_code else None,
        discount_cents=order.discount_cents,
        total_cents=order.total_cents,
        vat_included_cents=pricing.vat_included(order.total_cents),
    )


@router.post("/{order_id}/refunds", response_model=RefundResultOut)
def create_refund(
    order_id: int, body: RefundCreate, session: DbSession, user: Staff, channel: Channel
):
    try:
        return refunds.refund_order(session, order_id, user, channel, **body.model_dump())
    except refunds.RefundError as error:
        raise HTTPException(error.status_code, error.message) from error


@router.post("/{order_id}/resend-receipt", status_code=202)
def resend_receipt(order_id: int, session: DbSession, user: Staff, channel: Channel):
    order = load_order(session, order_id)
    if refunds.paid_cents(order) == 0:
        raise HTTPException(409, "Order has no captured payment, there is no receipt")
    # Mock: no real e-mail is sent, only the audit entry.
    audit.record(session, user, channel, "resend_receipt", "order", order.id)
    session.commit()
    return {"order_id": order.id, "sent_to": order.customer_email}
