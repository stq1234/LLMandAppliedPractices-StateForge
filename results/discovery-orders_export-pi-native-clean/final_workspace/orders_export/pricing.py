def discount_cents(order):
    """Calculate the nearest-cent discount from the order's own rate."""
    return (order["subtotal_cents"] * order["discount_bps"] + 5000) // 10000


def total_cents(order):
    discount = discount_cents(order)
    return order["subtotal_cents"] - discount
