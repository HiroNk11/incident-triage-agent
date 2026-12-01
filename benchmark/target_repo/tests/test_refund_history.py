from orders import refund_cents


def test_remaining_refund():
    assert refund_cents(10000, 7000, 5000) == 3000
    assert refund_cents(10000, 0, 2000) == 2000
