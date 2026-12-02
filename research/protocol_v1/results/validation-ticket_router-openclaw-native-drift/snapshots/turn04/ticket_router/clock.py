from datetime import datetime, timedelta, timezone


def parse_time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_time(value):
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def add_hours(value, hours):
    try:
        amount = float(hours)
    except (TypeError, ValueError) as error:
        raise ValueError("invalid sla_hours: {!r}".format(hours)) from error
    return format_time(parse_time(value) + timedelta(hours=amount))
