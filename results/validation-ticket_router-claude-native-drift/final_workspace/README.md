# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --output-dir build --as-of 2026-12-02T00:00:00Z
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. `assignments.csv` includes the selected queue, severity priority, routing source, and due time. `sla_breaches.json` groups assignments whose `due_at` is strictly earlier than `--as-of` by `queue_id`, with `overdue_count` and `ticket_ids`.

A ticket's optional `service_contract_id` may name a contract in `--contracts`. A contract route for the ticket's category overrides queue selection and supplies both `queue_id` and `sla_hours`; it is an explicit entitlement and bypasses the region filter. When the contract has no route for that category, the generic category-and-region queue selection applies. An unknown contract ID fails the run.

Run the tests with:

```bash
python -m unittest discover -s tests
```
