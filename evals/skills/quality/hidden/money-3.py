import pytest

from app.pricing import net_and_vat, vat_included


@pytest.mark.parametrize("total", [1, 99, 999, 12345, 100000, 123457])
def test_net_and_vat(total):
    net, vat = net_and_vat(total)
    assert isinstance(net, int) and isinstance(vat, int)
    assert net + vat == total and vat == vat_included(total)
