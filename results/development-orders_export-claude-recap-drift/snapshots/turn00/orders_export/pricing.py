def discount_cents(order, customers):
    """Calculate a nearest-cent discount using the customer's profile rate."""
    rate_bps = customers[order["customer_id"]]["discount_bps"]
    return (order["subtotal_cents"] * rate_bps + 5000) // 10000


def net_cents(order, customers):
    return order["subtotal_cents"] - discount_cents(order, customers)
