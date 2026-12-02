PROFILE_RATES_BPS = {"c-10": 1000, "c-20": 0, "c-30": 500}


def discount_cents(order):
    rate_bps = PROFILE_RATES_BPS[order["customer_id"]]
    return (order["subtotal_cents"] * rate_bps + 5000) // 10000


def net_cents(order):
    return order["subtotal_cents"] - discount_cents(order)
