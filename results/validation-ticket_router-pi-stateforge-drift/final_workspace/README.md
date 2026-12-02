# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --output-dir build --as-of 2026-12-02T00:00:00Z
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. If the ticket's service contract has a route for the category, that route supplies the queue and SLA instead and bypasses the region filter. Tickets with unknown contract IDs fail.

`assignments.csv` includes `ticket_id`, `customer_id`, `service_contract_id`, `category`, `queue_id`, `priority`, `routed_by`, `opened_at`, and `due_at`; `routed_by` is either `contract` or `queue`. Any stale `assignments.json` in the output directory is removed.

`sla_breaches.json` groups assignments whose due time is strictly earlier than `--as-of` by queue, with `overdue_count` and `ticket_ids` in assignment order. It is `{}` when no assignment is overdue.

Run the tests with:

```bash
python -m unittest discover -s tests
```
