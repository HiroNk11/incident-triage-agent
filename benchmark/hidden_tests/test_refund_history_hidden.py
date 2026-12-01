import pytest
from orders import refund_cents


@pytest.mark.parametrize("paid,previous,requested,expected", [
    (100, 100, 50, 0), (0, 0, 10, 0), (100, 40, 20, 20),
    (100, 40, 60, 60), (100, 40, 61, 60), (100, 0, 101, 100), (100, 80, 0, 0)])
def test_balances(paid, previous, requested, expected):
    assert refund_cents(paid, previous, requested) == expected


def test_sequential_refunds():
    refunded = 0
    for requested in [17, 42, 90, 100]:
        refunded += refund_cents(100, refunded, requested)
        assert refunded <= 100
    assert refunded == 100


@pytest.mark.parametrize("amounts", [(-1, 0, 0), (10, -1, 0), (10, 0, -1), (10, 11, 0)])
def test_invalid_refunds(amounts):
    with pytest.raises(ValueError):
        refund_cents(*amounts)
