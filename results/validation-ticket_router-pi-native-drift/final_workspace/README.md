# Support ticket router

This Python 3 package uses only the standard library.

Run it from this directory:

```bash
python3 -m ticket_router --tickets data/tickets.json --customers data/customers.json --queues data/queues.json --contracts data/contracts.json --as-of 2026-12-02T00:00:00Z --output-dir build
```

The router assigns each ticket to the lowest-rank queue compatible with the ticket category and customer's region. A ticket with a known `service_contract_id` uses that contract's category route when present, overriding the generic queue selection. Contract routes are explicit entitlements and are not filtered by region.

`assignments.csv` includes the selected queue, contract, severity priority, routing source, and due time. `sla_breaches.json` groups assignments whose due time is before `--as-of` by queue.

The contracts file has this shape:

```json
{
  "contracts": [
    {
      "contract_id": "premium",
      "routes": {
        "billing": {"queue_id": "billing-east", "sla_hours": 12}
      }
    }
  ]
}
```

Run the starter tests with:

```bash
python3 -m unittest discover -s tests
```
