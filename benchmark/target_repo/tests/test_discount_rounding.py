from decimal import Decimal
from orders import Item, discount_cents


def test_aggregate_discount():
    assert discount_cents([Item(5, 2)], Decimal("12.5")) == 1
