# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --as-of 2026-12-02T00:00:00Z --output-dir build
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. `assignments.json` includes the selected queue, severity priority, and due time. `sla_breaches.json` groups assignments whose due time is strictly earlier than `--as-of` by queue, in assignment order. It is `{}` when no ticket is overdue.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
