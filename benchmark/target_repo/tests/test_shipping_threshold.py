from orders import shipping_cents


def test_threshold():
    assert shipping_cents(5000) == 0
    assert shipping_cents(4999) == 500
