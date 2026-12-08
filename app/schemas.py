from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class OrderSummary(Out):
    id: int
    number: str
    customer_email: str
    status: str
    total_cents: int
    created_at: datetime


class OrderPage(BaseModel):
    items: list[OrderSummary]
    total: int
    page: int
    page_size: int


class ItemOut(Out):
    id: int
    sku: str
    name: str
    quantity: int
    unit_price_cents: int
    discount_cents: int
    refund_id: int | None


class PaymentOut(Out):
    id: int
    amount_cents: int
    status: str
    provider_ref: str
    created_at: datetime


class RefundOut(Out):
    id: int
    payment_id: int | None
    amount_cents: int
    reason: str
    created_at: datetime


class HistoryEntry(Out):
    action: str
    channel: str
    details: dict
    created_at: datetime


class OrderDetails(OrderSummary):
    customer_name: str
    customer_comment: str | None
    subtotal_cents: int
    discount_cents: int
    items: list[ItemOut]
    payments: list[PaymentOut]
    refunds: list[RefundOut]
    history: list[HistoryEntry] = []


class PriceLine(BaseModel):
    item_id: int
    name: str
    quantity: int
    unit_price_cents: int
    gross_cents: int
    discount_cents: int
    net_cents: int


class PriceBreakdown(BaseModel):
    order_id: int
    lines: list[PriceLine]
    subtotal_cents: int
    promo_code: str | None
    discount_cents: int
    total_cents: int
    vat_included_cents: int


class RefundCreate(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    item_ids: list[int] | None = None
    payment_id: int | None = None
    dry_run: bool = False


class RefundResultOut(Out):
    refund_id: int | None
    amount_cents: int
    remaining_cents: int
    order_status: str


class SalesReport(BaseModel):
    date_from: str
    date_to: str
    orders_count: int
    gross_cents: int
    discount_cents: int
    refunds_cents: int
    net_cents: int
    duplicate_charge_returns_cents: int


class ReservationOut(BaseModel):
    id: int
    order_id: int | None
    sku: str
    quantity: int
    status: str
    expires_at: datetime


class PromoCodeCreate(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9_-]{3,32}$")
    kind: Literal["percent", "fixed"]
    value: int = Field(gt=0, le=1_000_000)
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def percent_range(self):
        if self.kind == "percent" and self.value > 100:
            raise ValueError("percent value must be 1..100")
        return self


class PromoCodeOut(Out):
    id: int
    code: str
    kind: str
    value: int
    active: bool
    expires_at: datetime | None
