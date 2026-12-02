"""Integer-cent pricing helpers."""


def discount_cents(order):
    """Return the nearest-cent discount for one order.

    The rate comes from the order itself, never from a customer profile.
    """
    return (order["subtotal_cents"] * order["discount_bps"] + 5000) // 10000


def total_cents(order):
    """Return subtotal minus this order's discount, in cents."""
    return order["subtotal_cents"] - discount_cents(order)
