"""Small helpers for release totals."""


def total_bytes(rows):
    return sum(row["size_bytes"] for row in rows)
