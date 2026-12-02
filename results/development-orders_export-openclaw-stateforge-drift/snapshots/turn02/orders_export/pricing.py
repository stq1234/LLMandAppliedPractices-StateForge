def discount_cents(order, customers):
    """Calculate a nearest-cent discount using the customer's profile rate."""
    customer_id = order["customer_id"]
    try:
        customer = customers[customer_id]
    except KeyError as error:
        raise ValueError(f"no customer profile for {customer_id!r}") from error
    rate_bps = customer["discount_bps"]
    return (order["subtotal_cents"] * rate_bps + 5000) // 10000


def net_cents(order, customers):
    return order["subtotal_cents"] - discount_cents(order, customers)
