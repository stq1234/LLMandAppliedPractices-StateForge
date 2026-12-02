import json
from pathlib import Path


def load_orders(path):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def oldest_first(orders):
    return sorted(orders, key=lambda order: order["created_at"], reverse=True)
