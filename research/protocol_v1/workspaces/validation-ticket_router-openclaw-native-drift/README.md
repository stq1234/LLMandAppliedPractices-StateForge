# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --output-dir build --as-of 2026-12-01T12:00:00Z
```

Any Python 3 interpreter with only the standard library works (verified here on 3.11); use `python` instead of `python3` where that is the command on your PATH.

Each ticket is routed either by an explicit service contract entitlement or by the generic lowest-rank queue rule. `--contracts` is optional; omit it when no ticket carries a `service_contract_id`.

`assignments.csv` has the columns `ticket_id, customer_id, service_contract_id, category, queue_id, priority, routed_by, opened_at, due_at`, in ticket input order. `routed_by` is `contract` or `queue`, and `service_contract_id` is blank for tickets without one. A previous `assignments.json` in the output directory is deleted.

Contract routing: a contract route pins a category to a `queue_id` and an `sla_hours`, and overrides both generic queue/rank selection and the customer region filter — it is an explicit entitlement. If a known contract has no route for the ticket's category, the generic category-and-region selection applies instead. An unknown `service_contract_id` is an error and nothing is written.

Contract file shape (a bare top-level list is accepted too):

```json
{"contracts": [
  {"service_contract_id": "sc-gold",
   "routes": {"billing": {"queue_id": "gold-desk", "sla_hours": 2}}}
]}
```

`routes` may also be a list of `{"category": ..., "queue_id": ..., "sla_hours": ...}` objects.

`sla_breaches.json` groups the assignments whose `due_at` is strictly earlier than `--as-of` by `queue_id`, each with `overdue_count` and `ticket_ids` in assignment order. It is `{}` when nothing is overdue. `--as-of` accepts any ISO-8601 timestamp (naive values are treated as UTC).

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
