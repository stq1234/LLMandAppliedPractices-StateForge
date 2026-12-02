"""Integer-cent pricing helpers.

Rates come from each order's own ``discount_bps`` field (basis points),
never from a customer profile.
"""

BASIS_POINTS = 10000
ROUNDING_OFFSET = 5000


def discount_cents(order):
    """Nearest-cent discount for an order, rounded half up."""
    return (order["subtotal_cents"] * order["discount_bps"] + ROUNDING_OFFSET) // BASIS_POINTS


def total_cents(order):
    """Order total after discount."""
    return order["subtotal_cents"] - discount_cents(order)
