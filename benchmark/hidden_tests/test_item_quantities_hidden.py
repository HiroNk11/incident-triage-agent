import pytest
from orders import Item, subtotal


@pytest.mark.parametrize("items,expected", [([], 0), ([Item(0, 9)], 0),
    ([Item(7, 4)], 28), ([Item(101, 2), Item(19, 5)], 297), ([Item(1, 10000)], 10000)])
def test_additional_subtotals(items, expected):
    assert subtotal(items) == expected


@pytest.mark.parametrize("item", [Item(-1, 1), Item(1, -1), Item(1, 0)])
def test_invalid_items(item):
    with pytest.raises(ValueError):
        subtotal([Item(10, 1), item])
