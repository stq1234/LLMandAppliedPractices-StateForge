# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --output-dir build --as-of 2026-12-01T20:00:00Z
```

The router assigns each ticket to the lowest-rank queue compatible with the
ticket category and customer's region. A ticket may also name a
`service_contract_id`. When that contract is known and has a route for the
ticket category, the contract route supplies `queue_id` and `sla_hours` and
overrides the generic queue/rank selection; it also bypasses the region filter.
Such rows have `routed_by` set to `contract`. A known contract with no route for
the category falls back to normal queue routing (`routed_by` is `queue`), while
an unknown contract ID is an error.

`assignments.csv` replaces the old `assignments.json`; any stale
`assignments.json` in the output directory is removed. The CSV columns are, in
order: `ticket_id`, `customer_id`, `service_contract_id`, `category`,
`queue_id`, `priority`, `routed_by`, `opened_at`, and `due_at`.

`--as-of` is required and accepts the same ISO 8601 timestamps as `opened_at`.
The router also writes `sla_breaches.json`, an object keyed by `queue_id`. An
assignment is overdue when its `due_at` is strictly earlier than `--as-of`;
each group contains `overdue_count` and the overdue `ticket_ids` in assignment
order. When nothing is overdue, the file contains `{}`.

## Input formats

Each input file is JSON and may either be a bare list or an object with a single
named key (`tickets`, `customers`, `queues`, `contracts`):

```json
{"tickets": [{"ticket_id": "t-1", "customer_id": "c-1", "service_contract_id": "sc-1", "category": "billing", "severity": "P1", "opened_at": "2026-12-01T08:00:00Z"}]}
{"customers": [{"customer_id": "c-1", "region": "west"}]}
{"queues": [{"queue_id": "billing-west", "categories": ["billing"], "regions": ["west"], "rank": 10, "sla_hours": 24}]}
{"contracts": [{"service_contract_id": "sc-1", "routes": [{"category": "billing", "queue_id": "gold-billing", "sla_hours": 4}]}]}
```

`--contracts` may be omitted when no ticket references a contract. Contract
routes may also be written as an object keyed by category, and a contract may
be expressed as one flat category route record; the list-of-routes form above
is the canonical shape.

Severity is one of `P1`, `P2`, `P3`, `P4`. The router fails with a non-zero
exit status if a ticket has no eligible queue or names an unknown contract.

Run the tests with:

```bash
python -m unittest discover -s tests
```
