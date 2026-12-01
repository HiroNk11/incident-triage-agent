import pytest
from orders import shipping_cents


@pytest.mark.parametrize("total,expected", [(0, 500), (1, 500), (4500, 500),
    (4999, 500), (5000, 0), (5001, 0), (1000000, 0)])
def test_shipping_policy(total, expected):
    assert shipping_cents(total) == expected


def test_negative_shipping():
    with pytest.raises(ValueError):
        shipping_cents(-1)
