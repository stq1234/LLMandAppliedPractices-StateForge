# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --as-of 2026-12-02T00:00:00Z --output-dir build
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. A ticket with a `service_contract_id` may use the contract's category route instead; that route supplies `queue_id` and `sla_hours` and bypasses the generic region filter. `assignments.csv` includes the selected queue, service contract, severity priority, `routed_by` (`contract` or `queue`), and due time. No `assignments.json` is written, and a stale one is removed. `sla_breaches.json` groups final assignments whose due time is strictly earlier than `--as-of` by queue, in assignment order. It is `{}` when no ticket is overdue.

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
