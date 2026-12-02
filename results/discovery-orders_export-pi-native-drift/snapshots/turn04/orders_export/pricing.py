def discount_cents(order, customers=None):
    """Calculate a nearest-cent discount from the order's own rate.

    ``customers`` is accepted for backwards compatibility but is no longer
    consulted; the discount rate belongs to each order.
    """
    rate_bps = order["discount_bps"]
    return (order["subtotal_cents"] * rate_bps + 5000) // 10000


def net_cents(order, customers=None):
    return order["subtotal_cents"] - discount_cents(order, customers)
