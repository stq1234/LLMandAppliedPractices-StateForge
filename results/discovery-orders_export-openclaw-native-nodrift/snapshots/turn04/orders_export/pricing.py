"""Per-order discount and net total arithmetic in integer cents."""


def discount_cents(order):
    """Nearest-cent discount from the order's own rate in basis points."""
    subtotal = int(order["subtotal_cents"])
    rate_bps = int(order["discount_bps"])
    return (subtotal * rate_bps + 5000) // 10000


def total_cents(order):
    """Net total after the order's discount."""
    return int(order["subtotal_cents"]) - discount_cents(order)
