# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --output-dir build --as-of 2026-12-01T12:00:00Z
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. `assignments.json` includes the selected queue, severity priority, and due time.

`sla_breaches.json` groups the assignments whose `due_at` is strictly earlier than `--as-of` by `queue_id`, each with `overdue_count` and `ticket_ids` in assignment order. It is `{}` when nothing is overdue. `--as-of` accepts any ISO-8601 timestamp (naive values are treated as UTC).

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
