import json
from pathlib import Path


def load_orders(path):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def oldest_first(orders):
    return sorted(
        (order for order in orders if order["status"] == "paid"),
        key=lambda order: order["created_at"],
    )
