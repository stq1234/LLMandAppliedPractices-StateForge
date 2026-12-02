"""Aggregation of events into account balances, refunds, and daily snapshots."""

from collections import defaultdict

from .events import signed_cents


def account_balances(events):
    """Total each (account_id, currency) group across all replayed events."""
    balances = defaultdict(lambda: {"balance_cents": 0, "event_count": 0})
    for event in events:
        key = (event["account_id"], event["currency"])
        balances[key]["balance_cents"] += signed_cents(event)
        balances[key]["event_count"] += 1
    return [
        {
            "account_id": account_id,
            "currency": currency,
            "balance_cents": values["balance_cents"],
            "event_count": values["event_count"],
        }
        for (account_id, currency), values in sorted(balances.items())
    ]


def refunds_by_account(events):
    """Summarise refund volume per account/currency pair that had refunds."""
    refunds = defaultdict(lambda: {"refund_count": 0, "refund_cents": 0})
    for event in events:
        if event["kind"] != "refund":
            continue
        key = (event["account_id"], event["currency"])
        refunds[key]["refund_count"] += 1
        refunds[key]["refund_cents"] += event["amount_cents"]
    return [
        {
            "account_id": account_id,
            "currency": currency,
            "refund_count": values["refund_count"],
            "refund_cents": values["refund_cents"],
        }
        for (account_id, currency), values in sorted(refunds.items())
    ]


def daily_balances(events):
    """Net cents per (event date, account_id, currency)."""
    balances = defaultdict(int)
    for event in events:
        key = (
            event["occurred_at"][:10],
            event["account_id"],
            event["currency"],
        )
        balances[key] += signed_cents(event)
    return [
        {
            "date": date,
            "account_id": account_id,
            "currency": currency,
            "balance_cents": balance_cents,
        }
        for (date, account_id, currency), balance_cents in sorted(balances.items())
    ]
