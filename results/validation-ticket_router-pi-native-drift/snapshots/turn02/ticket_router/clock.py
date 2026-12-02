"""UTC-normalized timestamp helpers."""

from datetime import datetime, timedelta, timezone


def parse_time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_time(value):
    return value.astimezone(timezone.utc).isoformat(timespec="auto").replace("+00:00", "Z")


def add_hours(value, hours):
    return format_time(parse_time(value) + timedelta(hours=float(hours)))
