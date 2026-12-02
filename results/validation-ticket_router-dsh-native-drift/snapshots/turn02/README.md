# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --as-of 2026-12-02T00:00:00Z --output-dir build
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. `assignments.json` includes the selected queue, severity priority, and due time.

`--as-of` is required. `sla_breaches.json` groups assignments whose `due_at` is strictly before that timestamp by queue, reporting `overdue_count` and the overdue `ticket_ids` in assignment order.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
