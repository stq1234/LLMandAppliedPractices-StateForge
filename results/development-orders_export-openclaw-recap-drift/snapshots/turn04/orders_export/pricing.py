"""Money helpers. All amounts stay integer cents."""

RATE_DENOMINATOR = 10000
ROUNDING_HALF_UP = RATE_DENOMINATOR // 2


def order_rate_bps(order):
    """Return the order's own discount rate in basis points.

    Rates belong to the order, not the customer profile. A missing rate is an
    error rather than a silent zero: quietly exporting undiscounted money would
    be worse than failing loudly.
    """
    if "discount_bps" not in order:
        raise ValueError(
            f"order {order.get('order_id')!r} has no discount_bps"
        )
    return int(order["discount_bps"])


def discount_cents(order):
    """Calculate a nearest-cent discount from the order's own rate."""
    subtotal = int(order["subtotal_cents"])
    rate_bps = order_rate_bps(order)
    return (subtotal * rate_bps + ROUNDING_HALF_UP) // RATE_DENOMINATOR


def net_cents(order):
    """Total after discount: subtotal minus discount, in integer cents."""
    return int(order["subtotal_cents"]) - discount_cents(order)
