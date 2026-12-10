from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.config import SUPPORT_REFUND_LIMIT_CENTS
from app.models import Order, OrderItem, Refund, User


class RefundError(Exception):
    def __init__(self, status_code: int, message: str, requested_cents: int | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        # Amount the caller asked for, in cents; None if it could not be worked out.
        self.requested_cents = requested_cents


@dataclass
class RefundResult:
    refund_id: int | None
    amount_cents: int
    remaining_cents: int
    order_status: str


def paid_cents(order: Order) -> int:
    return sum(p.amount_cents for p in order.payments if p.status == "captured")


def refunded_cents(order: Order) -> int:
    return sum(r.amount_cents for r in order.refunds)


def _select_amount(
    order: Order, item_ids: list[int] | None, payment_id: int | None
) -> tuple[int, list[OrderItem]]:
    if item_ids is not None and payment_id is not None:
        raise RefundError(422, "Pass item_ids or payment_id, not both")

    if payment_id is not None:
        captured = [p for p in order.payments if p.status == "captured"]
        payment = next((p for p in captured if p.id == payment_id), None)
        if payment is None or len(captured) < 2:
            raise RefundError(422, "payment_id is only for returning a duplicate captured payment")
        if any(r.payment_id == payment_id for r in order.refunds):
            raise RefundError(
                409, "This payment was already returned", requested_cents=payment.amount_cents
            )
        return payment.amount_cents, []

    available = {i.id: i for i in order.items if i.refund_id is None}
    if item_ids is None:
        return paid_cents(order) - refunded_cents(order), list(available.values())

    if not item_ids or len(set(item_ids)) != len(item_ids):
        raise RefundError(422, "item_ids must be a non-empty list without duplicates")
    unknown = [i for i in item_ids if i not in available]
    if unknown:
        raise RefundError(409, f"Items not in this order or already refunded: {unknown}")
    items = [available[i] for i in item_ids]
    return sum(i.net_cents for i in items), items


def refund_order(
    session: Session,
    order_id: int,
    user: User,
    channel: str,
    reason: str,
    item_ids: list[int] | None = None,
    payment_id: int | None = None,
    dry_run: bool = False,
) -> RefundResult:
    try:
        return _refund_order(
            session, order_id, user, channel, reason, item_ids, payment_id, dry_run
        )
    except RefundError as error:
        # Nothing was written before a refusal. An unknown order (404) has nothing to
        # audit; every other refusal leaves a trace, in the same way for api and mcp.
        if error.status_code != 404:
            audit.record(
                session,
                user,
                channel,
                "refund_denied",
                "order",
                order_id,
                amount_cents=error.requested_cents,
                reason=reason,
                status_code=error.status_code,
                dry_run=dry_run,
            )
            session.commit()
        raise


def _refund_order(
    session: Session,
    order_id: int,
    user: User,
    channel: str,
    reason: str,
    item_ids: list[int] | None = None,
    payment_id: int | None = None,
    dry_run: bool = False,
) -> RefundResult:
    # Row lock: parallel refunds of one order wait for each other.
    order = session.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise RefundError(404, "Order not found")

    amount, items = _select_amount(order, item_ids, payment_id)
    remaining = paid_cents(order) - refunded_cents(order)
    if amount <= 0 or amount > remaining:
        raise RefundError(
            409,
            f"Cannot refund {amount} cents; refundable now: {remaining} cents",
            requested_cents=amount,
        )

    # The limit covers all refunds of the order, so it cannot be split into small ones.
    if user.role == "support" and refunded_cents(order) + amount > SUPPORT_REFUND_LIMIT_CENTS:
        raise RefundError(
            403,
            f"Support may refund at most {SUPPORT_REFUND_LIMIT_CENTS} cents per order; "
            "ask a manager",
            requested_cents=amount,
        )

    left = remaining - amount
    net_paid_status = "refunded" if left == 0 else "partially_refunded"
    status = "paid" if left >= order.total_cents else net_paid_status
    if dry_run:
        return RefundResult(None, amount, left, status)

    refund = Refund(
        order_id=order.id,
        payment_id=payment_id,
        amount_cents=amount,
        reason=reason,
        created_by=user.id,
    )
    order.refunds.append(refund)
    session.flush()
    for item in items:
        item.refund_id = refund.id
    order.status = status
    audit.record(
        session, user, channel, "refund", "order", order.id, amount_cents=amount, reason=reason
    )
    session.commit()
    return RefundResult(refund.id, amount, left, status)
