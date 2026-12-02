# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --as-of 2026-12-02T00:00:00Z --output-dir build
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. A ticket's known `service_contract_id` can override that choice when the contract has a route for the category; those explicit routes bypass the region filter. Unknown contract IDs fail.

`assignments.csv` includes the selected queue, service contract, severity priority, routing source, and due time. `--as-of` is required. `sla_breaches.json` groups assignments whose `due_at` is strictly before that timestamp by queue, reporting `overdue_count` and the overdue `ticket_ids` in assignment order.

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
