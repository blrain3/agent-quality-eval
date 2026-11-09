from pricing import order_total


def test_regular_orders():
    assert order_total(2000) == 2500
    assert order_total(6000) == 6000


def test_free_shipping_threshold():
    assert order_total(5000) == 5000
