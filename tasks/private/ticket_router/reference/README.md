# Support ticket router

This Python 3 package uses only the standard library.

```bash
python -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --as-of 2026-12-01T11:00:00Z --output-dir build
```

Ticket-specific contract routes override generic region queues. The command writes `assignments.csv` and the SLA breach report from those final assignments.
