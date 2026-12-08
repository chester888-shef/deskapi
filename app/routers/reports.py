from datetime import UTC, date, datetime, time, timedelta

from fastapi import APIRouter
from sqlalchemy import func, select

from app.auth import AnyRole, DbSession
from app.models import Order, Payment, Refund
from app.routers.orders import day_range
from app.schemas import SalesReport

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/sales", response_model=SalesReport)
def sales_report(date_from: date, date_to: date, session: DbSession, user: AnyRole):
    paid = select(Payment.id).where(Payment.order_id == Order.id, Payment.status == "captured")
    count, gross, discount = session.execute(
        select(
            func.count(),
            func.coalesce(func.sum(Order.total_cents), 0),
            func.coalesce(func.sum(Order.discount_cents), 0),
        ).where(*day_range(date_from, date_to), paid.exists())
    ).one()

    start = datetime.combine(date_from, time.min, UTC)
    end = datetime.combine(date_to + timedelta(days=1), time.min, UTC)

    def refund_sum(*extra) -> int:
        statement = select(func.coalesce(func.sum(Refund.amount_cents), 0)).where(
            Refund.created_at >= start, Refund.created_at < end, *extra
        )
        return int(session.scalar(statement))

    refunded = refund_sum(Refund.payment_id.is_(None))
    return SalesReport(
        date_from=date_from.isoformat(),
        date_to=date_to.isoformat(),
        orders_count=count,
        gross_cents=int(gross),
        discount_cents=int(discount),
        refunds_cents=refunded,
        net_cents=int(gross) - refunded,
        duplicate_charge_returns_cents=refund_sum(Refund.payment_id.is_not(None)),
    )
