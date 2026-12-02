def discount_cents(order, customers=None):
    """Calculate a nearest-cent discount using the order's own rate."""
    subtotal_cents = int(order["subtotal_cents"])
    rate_bps = int(order["discount_bps"])
    return (subtotal_cents * rate_bps + 5000) // 10000


def net_cents(order, customers=None):
    return int(order["subtotal_cents"]) - discount_cents(order)
