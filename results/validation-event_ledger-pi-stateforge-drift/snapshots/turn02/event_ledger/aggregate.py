from collections import defaultdict

from .events import signed_cents


def account_balances(events):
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


def refund_totals(events):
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


refunds_by_account = refund_totals


def daily_balances(events):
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
