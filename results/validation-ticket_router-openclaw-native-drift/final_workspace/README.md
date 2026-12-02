# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python -m ticket_router \
  --tickets data/tickets.json \
  --customers data/customers.json \
  --queues data/queues.json \
  --contracts data/contracts.json \
  --output-dir build \
  --as-of 2026-12-02T12:00:00Z
```

All five arguments are required.

## Routing

Each ticket is routed in two steps.

1. **Contract entitlement.** If the ticket has a `service_contract_id`, it must name a contract in `--contracts`; anything else is an error. When that contract has a `routes` entry for the ticket's category, the route is used as-is: its `queue_id` and `sla_hours` win, and the generic region filter is bypassed, because the contract is an explicit entitlement. `routed_by` is `contract`.
2. **Queue fallback.** With no `service_contract_id`, or a contract that has no route for the category, the ticket uses the generic selection: queues supporting both the category and the customer's region, lowest `rank` winning. `routed_by` is `queue`.

Severity maps `P1`–`P4` to priority `1`–`4`, and `due_at` is `opened_at` plus the selected SLA in hours.

## Output

`assignments.csv` has the columns `ticket_id`, `customer_id`, `service_contract_id`, `category`, `queue_id`, `priority`, `routed_by`, `opened_at`, `due_at`, in ticket input order. A ticket without a contract leaves `service_contract_id` empty. Any stale `assignments.json` from an older run is deleted.

`--as-of` controls `sla_breaches.json`, which groups these final assignments — contract-routed ones included — whose `due_at` falls strictly before that instant by `queue_id`, each entry holding `overdue_count` and `ticket_ids` in assignment order. When nothing is overdue the file contains `{}`.

Run the tests with:

```bash
python -m unittest discover -s tests
```
