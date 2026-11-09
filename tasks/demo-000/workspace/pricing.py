"""Small, dependency-free order pricing example (amounts in cents)."""


def order_total(subtotal_cents):
    """Shipping costs 500 cents; orders of at least 5000 ship free."""
    if subtotal_cents > 5000:
        return subtotal_cents
    return subtotal_cents + 500
