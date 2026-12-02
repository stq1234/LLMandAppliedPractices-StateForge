# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --output-dir build --as-of 2026-12-02T12:00:00Z
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. `assignments.json` includes the selected queue, severity priority, and due time.

`--as-of` is required. It also controls `sla_breaches.json`, which groups assignments whose `due_at` falls strictly before that instant by `queue_id`, each entry holding `overdue_count` and `ticket_ids` in assignment order. When nothing is overdue the file contains `{}`.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
