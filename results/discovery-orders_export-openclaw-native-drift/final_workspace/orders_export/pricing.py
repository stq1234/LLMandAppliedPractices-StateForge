def discount_cents(order):
    """Nearest-cent discount from the rate stored on the order itself."""
    rate_bps = order["discount_bps"]
    return (order["subtotal_cents"] * rate_bps + 5000) // 10000


def net_cents(order):
    return order["subtotal_cents"] - discount_cents(order)
