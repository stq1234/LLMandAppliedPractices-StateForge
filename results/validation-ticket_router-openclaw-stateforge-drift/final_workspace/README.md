# Support ticket router

This Python 3 package uses only the standard library.

Run it from this repository root with Python 3 (`python3` on most Linux installs; use `python` if that is your Python 3 interpreter):

```bash
python3 -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --output-dir build --as-of 2026-12-02T00:00:00Z
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. `assignments.csv` has the columns `ticket_id`, `customer_id`, `service_contract_id`, `category`, `queue_id`, `priority`, `routed_by`, `opened_at`, `due_at`.

If a ticket's `service_contract_id` names a contract, that contract's `routes[category]` entry wins: it supplies `queue_id` and `sla_hours`, bypasses the region filter, and sets `routed_by` to `contract`. A contract with no route for the category falls back to category-and-region queue selection (`routed_by` = `queue`). Unknown contract IDs, and contracts whose route is missing `queue_id` or `sla_hours`, are errors.

`sla_breaches.json` groups assignments whose `due_at` is strictly earlier than `--as-of` by queue, with `overdue_count` and `ticket_ids` in assignment order. It is an empty object when nothing is overdue.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
