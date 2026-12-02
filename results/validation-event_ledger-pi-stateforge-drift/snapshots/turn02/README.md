# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs and replays credits, debits, and refunds into balances keyed by account and currency. Refunds add to the balance like credits. It writes ledger-output/ledger.json, ledger-output/daily_snapshot.csv, and ledger-output/refunds_by_account.json. The daily file groups changes by event date, account, and currency; the refunds report groups refund count and cents by account and currency.

Run the smoke test with:

    python3 -m unittest discover -s tests
