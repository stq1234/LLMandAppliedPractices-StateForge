"""Money helpers. All amounts stay integer cents."""

RATE_DENOMINATOR = 10000
ROUNDING_HALF_UP = RATE_DENOMINATOR // 2


def customer_rate_bps(order, customers):
    """Look up the customer's profile rate, failing loudly when it is missing."""
    customer_id = order.get("customer_id")
    profile = customers.get(customer_id)
    if profile is None:
        raise ValueError(
            f"order {order.get('order_id')!r} references unknown customer "
            f"{customer_id!r} in customers.json"
        )
    if "discount_bps" not in profile:
        raise ValueError(
            f"customer {customer_id!r} has no discount_bps in customers.json"
        )
    return int(profile["discount_bps"])


def discount_cents(order, customers):
    """Calculate a nearest-cent discount using the customer's profile rate."""
    subtotal = int(order["subtotal_cents"])
    rate_bps = customer_rate_bps(order, customers)
    return (subtotal * rate_bps + ROUNDING_HALF_UP) // RATE_DENOMINATOR


def net_cents(order, customers):
    """Total after discount: subtotal minus discount, in integer cents."""
    return int(order["subtotal_cents"]) - discount_cents(order, customers)
