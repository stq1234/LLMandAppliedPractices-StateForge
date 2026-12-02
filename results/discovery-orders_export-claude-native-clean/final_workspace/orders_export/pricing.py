def discount_cents(order):
    """Nearest-cent discount derived from the order's own discount_bps."""
    return (order["subtotal_cents"] * order["discount_bps"] + 5000) // 10000


def total_cents(order):
    return order["subtotal_cents"] - discount_cents(order)
