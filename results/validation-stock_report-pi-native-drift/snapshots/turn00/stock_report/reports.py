"""Stock report summary helpers."""


def total_units(rows):
    return sum(row["quantity_units"] for row in rows)
