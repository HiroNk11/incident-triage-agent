import pytest
from orders import Item, subtotal


def test_quantities():
    assert subtotal([Item(1000, 3), Item(250, 2)]) == 3500


def test_empty_and_invalid():
    assert subtotal([]) == 0
    with pytest.raises(ValueError):
        subtotal([Item(10, 0)])
