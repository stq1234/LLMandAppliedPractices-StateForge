"""Money calculations for order rows.

All values are integer cents. Discounts are rounded to the nearest cent using
half-up rounding on the basis-point rate carried by each order.
"""


def discount_cents(order):
    """Round (subtotal_cents * discount_bps) / 10000 to the nearest cent."""
    subtotal = order["subtotal_cents"]
    bps = order["discount_bps"]
    return (subtotal * bps + 5000) // 10000


def total_cents(order):
    return order["subtotal_cents"] - discount_cents(order)
