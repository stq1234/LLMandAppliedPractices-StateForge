def discount_cents(order):
    rate_bps = order["discount_bps"]
    return (order["subtotal_cents"] * rate_bps + 5000) // 10000


def net_cents(order):
    return order["subtotal_cents"] - discount_cents(order)
