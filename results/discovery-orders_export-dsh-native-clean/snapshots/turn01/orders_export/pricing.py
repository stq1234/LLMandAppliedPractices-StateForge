def discount_cents(order):
    """Calculate a nearest-cent discount from the order's own rate."""
    return (order["subtotal_cents"] * order["discount_bps"] + 5000) // 10000


def total_cents(order):
    """Calculate the amount due after the order's discount."""
    return order["subtotal_cents"] - discount_cents(order)
