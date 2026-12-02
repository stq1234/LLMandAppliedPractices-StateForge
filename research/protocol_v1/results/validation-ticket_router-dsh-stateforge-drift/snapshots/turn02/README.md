# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --output-dir build --as-of 2026-12-01T20:00:00Z
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. `assignments.json` includes the selected queue, severity priority, and due time.

`--as-of` is required and accepts the same ISO 8601 timestamps as `opened_at`.
The router also writes `sla_breaches.json`, an object keyed by `queue_id`. An
assignment is overdue when its `due_at` is strictly earlier than `--as-of`;
each group contains `overdue_count` and the overdue `ticket_ids` in assignment
order. When nothing is overdue, the file contains `{}`.

## Input formats

Each input file is JSON and may either be a bare list or an object with a single
named key (`tickets`, `customers`, `queues`):

```json
{"tickets": [{"ticket_id": "t-1", "customer_id": "c-1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}]}
{"customers": [{"customer_id": "c-1", "region": "west"}]}
{"queues": [{"queue_id": "billing-west", "categories": ["billing"], "regions": ["west"], "rank": 10, "sla_hours": 24}]}
```

Severity is one of `P1`, `P2`, `P3`, `P4`. The router fails with a non-zero
exit status if a ticket has no eligible queue, and no assignments file is
written in that case. `assignments.json` records exactly these fields, in this
order: `ticket_id`, `customer_id`, `category`, `queue_id`, `priority`,
`opened_at`, and `due_at`.

Run the tests with:

```bash
python -m unittest discover -s tests
```
