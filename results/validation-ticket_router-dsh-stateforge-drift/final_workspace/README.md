# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --output-dir build --as-of 2026-12-01T17:00:00Z
```

The `--contracts` file is a JSON object with a `contracts` array. Each contract has a `contract_id` and a `routes` object keyed by category; each category route contains a `queue_id` and `sla_hours`.

Each ticket has a `service_contract_id` that refers to a `contract_id`. A known contract's category route overrides generic queue/rank selection and supplies both the queue and SLA; contract routes bypass the generic region filter. If a known contract has no route for the ticket's category, the router falls back to the lowest-rank queue matching the category and customer region. Unknown contract IDs fail.

`assignments.csv` is written with these columns:

```text
ticket_id,customer_id,service_contract_id,category,queue_id,priority,routed_by,opened_at,due_at
```

`routed_by` is either `contract` or `queue`. A stale `assignments.json` in the output directory is removed.

`--as-of` is required. `sla_breaches.json` is derived from the final assignments and groups those whose `due_at` is strictly earlier than `--as-of` by `queue_id`, with `overdue_count` and `ticket_ids` in assignment order. It is an empty object when nothing is overdue.

Tickets, customers, and queues may be supplied as JSON arrays or as objects with a top-level `tickets`, `customers`, or `queues` key. The command exits non-zero if a ticket has no eligible queue or an unknown contract.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
