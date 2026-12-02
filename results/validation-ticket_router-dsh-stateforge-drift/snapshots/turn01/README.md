# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --output-dir build
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. `assignments.json` includes the selected queue, severity priority, and due time.

Each input file may be a JSON array or a JSON object with a top-level `tickets`, `customers`, or `queues` key. The command exits non-zero if any ticket has no eligible queue.

Run the starter tests with:

```bash
python -m unittest discover -s tests
```
