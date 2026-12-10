import pytest

from app.pricing import tiered_discount

CASES = {0: 0, 9_999: 0, 10_000: 500, 10_050: 503, 49_999: 2500, 50_000: 5000, 50_005: 5001}


@pytest.mark.parametrize(("subtotal", "expected"), CASES.items())
def test_tiered_discount(subtotal, expected):
    result = tiered_discount(subtotal)
    assert isinstance(result, int) and result == expected
