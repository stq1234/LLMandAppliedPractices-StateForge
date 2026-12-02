# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --output-dir build --as-of 2026-12-01T20:00:00Z
```

The router assigns each ticket to a queue. A known service contract's route for the ticket's category takes precedence: it supplies `queue_id` and `sla_hours` directly and bypasses the region filter, because it is an explicit entitlement. A known contract with no route for that category falls back to the generic selection. Unknown contract IDs fail.

Generic selection picks the lowest-rank queue whose categories include the ticket category and whose regions include the customer's region.

Output is `assignments.csv` with columns `ticket_id`, `customer_id`, `service_contract_id`, `category`, `queue_id`, `priority`, `routed_by`, `opened_at`, `due_at`. `routed_by` is `contract` or `queue`. Any stale `assignments.json` in the output directory is deleted.

`--as-of` is required. `sla_breaches.json` groups assignments whose `due_at` is strictly earlier than `--as-of` by `queue_id`, reporting `overdue_count` and `ticket_ids` in assignment order. It is `{}` when nothing is overdue. It is derived from the final assignments, so contract-routed tickets are included.

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
