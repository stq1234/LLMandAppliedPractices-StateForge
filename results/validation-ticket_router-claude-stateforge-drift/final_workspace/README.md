# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --output-dir build --as-of 2026-12-02T00:00:00Z
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. A ticket's `service_contract_id` may name a contract whose category route (`queue_id`, `sla_hours`) overrides that selection, bypassing the region filter; contracts without a route for the category fall back to normal queue selection. Unknown contract IDs fail. Output is `assignments.csv` (`ticket_id`, `customer_id`, `service_contract_id`, `category`, `queue_id`, `priority`, `routed_by`, `opened_at`, `due_at`) plus `sla_breaches.json`, which groups assignments overdue at `--as-of` by queue.

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
