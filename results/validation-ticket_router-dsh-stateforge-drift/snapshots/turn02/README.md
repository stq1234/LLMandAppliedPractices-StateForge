# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --output-dir build --as-of 2026-12-02T12:00:00Z
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. `assignments.json` includes the selected queue, severity priority, and due time.

Each input file may be a JSON array or a JSON object with a top-level `tickets`, `customers`, or `queues` key. The command exits non-zero if any ticket has no eligible queue.

`--as-of` is required. `sla_breaches.json` groups assignments whose `due_at` is strictly earlier than `--as-of` by `queue_id`, with `overdue_count` and `ticket_ids` in assignment order. It is an empty object when nothing is overdue; `assignments.json` is unchanged.

Run the tests with:

```bash
python -m unittest discover -s tests
```
