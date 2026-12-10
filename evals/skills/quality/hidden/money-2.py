import pytest

from app.pricing import split_evenly


@pytest.mark.parametrize(
    ("total", "parts", "expected"),
    [
        (100, 3, [34, 33, 33]),
        (10, 4, [3, 3, 2, 2]),
        (0, 3, [0, 0, 0]),
        (7, 1, [7]),
        (5, 5, [1] * 5),
    ],
)
def test_split(total, parts, expected):
    result = split_evenly(total, parts)
    assert result == expected and all(isinstance(x, int) for x in result)


def test_parts_below_one_raise():
    with pytest.raises(ValueError):
        split_evenly(100, 0)
