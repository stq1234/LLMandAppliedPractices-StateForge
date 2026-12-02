def discount_cents(order):
    """Calculate a nearest-cent discount using the order's own rate."""
    rate_bps = order.get("discount_bps", 0)
    return (order["subtotal_cents"] * rate_bps + 5000) // 10000


def total_cents(order):
    return order["subtotal_cents"] - discount_cents(order)
