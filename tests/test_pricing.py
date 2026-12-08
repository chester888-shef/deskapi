import pytest

from app import pricing


def test_percent_discount_rounds_half_up():
    assert pricing.discount_for(1005, "percent", 10) == 101


def test_fixed_discount_never_exceeds_subtotal():
    assert pricing.discount_for(300, "fixed", 500) == 300


@pytest.mark.parametrize("total,weights", [(100, [1, 1, 1]), (501, [4999, 1999, 899]), (0, [5])])
def test_allocation_adds_up_exactly(total, weights):
    assert sum(pricing.allocate(total, weights)) == total


def test_vat_is_extracted_from_gross_price():
    assert pricing.vat_included(12000) == 2000
