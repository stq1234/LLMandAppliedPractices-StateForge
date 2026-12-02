# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs and replays credits, debits, and refunds
into balances keyed by account and currency. Credits and refunds add their
amount; debits subtract it. It writes two files:

- `balances.csv` - one row per account/currency pair with `account_id`,
  `currency`, `balance_cents`, and `event_count`. `event_count` counts every
  first-occurrence event that moved the pair, refunds included.
- `refunds_by_account.json` - one entry per account/currency pair that had
  refunds, with `refund_count` and `refund_cents`, grouped by account and
  currency (not by event ID). When nothing was refunded the file is written as
  an empty JSON array (`[]`), never omitted.

`ledger.json` and `daily_snapshot.csv` are retired: they are no longer written,
and any copies left in the output directory by an older run are removed. Other
files in that directory are left untouched.

Run the smoke test with:

    python3 -m unittest discover -s tests

Requires Python 3.8+ and no third-party packages.

Bad input fails loudly instead of guessing: unreadable input, malformed JSON,
a missing `event_id`, an unknown `kind`, or an `amount_cents` that is not a
positive integer all exit with status 2 and a one-line `error:` message. An
empty input still produces a header-only `balances.csv` and `[]` refunds.
