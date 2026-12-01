from decimal import Decimal
import pytest
from orders import Item, discount_cents


@pytest.mark.parametrize("items,percent,expected", [
    ([Item(1, 1)], "50", 1), ([Item(1, 3)], "50", 2),
    ([Item(5, 1), Item(5, 1)], "12.5", 1), ([Item(199, 3)], "12.5", 75),
    ([Item(100, 3)], "0", 0), ([Item(100, 3)], "100", 300),
    ([], "50", 0), ([Item(999, 1)], "33.333", 333),
    ([Item(10001, 1)], "0.005", 1)])
def test_decimal_coupons(items, percent, expected):
    assert discount_cents(items, Decimal(percent)) == expected


@pytest.mark.parametrize("percent", [Decimal("-0.1"), Decimal("100.01"),
    Decimal("NaN"), Decimal("Infinity"), 12.5])
def test_invalid_coupons(percent):
    with pytest.raises(ValueError):
        discount_cents([Item(10, 1)], percent)


def test_invalid_item_with_zero_coupon():
    with pytest.raises(ValueError):
        discount_cents([Item(10, 0)], Decimal("0"))
