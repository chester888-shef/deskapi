"""Price calculation. Order of steps: line totals -> subtotal -> promo discount -> total.

Prices include VAT, so VAT is only extracted from the total for information.
"""

from decimal import ROUND_HALF_UP, Decimal

from app.config import VAT_RATE_PERCENT


def round_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def discount_for(subtotal_cents: int, kind: str | None, value: int = 0) -> int:
    if kind is None:
        return 0
    if kind == "percent":
        return round_cents(Decimal(subtotal_cents) * value / 100)
    if kind == "fixed":
        return min(value, subtotal_cents)
    raise ValueError(f"unknown promo kind: {kind}")


def allocate(total_cents: int, weights: list[int]) -> list[int]:
    """Split total proportionally to weights so the parts add up exactly."""
    weight_sum = sum(weights)
    if weight_sum == 0:
        return [0] * len(weights)
    parts = [total_cents * w // weight_sum for w in weights]
    by_remainder = sorted(
        range(len(weights)), key=lambda i: -(total_cents * weights[i] % weight_sum)
    )
    for i in by_remainder[: total_cents - sum(parts)]:
        parts[i] += 1
    return parts


def vat_included(total_cents: int) -> int:
    return round_cents(Decimal(total_cents) * VAT_RATE_PERCENT / (100 + VAT_RATE_PERCENT))
