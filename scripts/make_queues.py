"""Write the selected small-study episode matrix; no model calls are made."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
harnesses = ["pi", "openclaw", "dsh", "claude"]
development = ["orders_export", "release_manifest"]
validation = ["config_router", "event_ledger", "ticket_router", "stock_report"]


def job(case, harness, method="native", condition="drift", phase="discovery"):
    return {"case":case, "harness":harness, "method":method, "condition":condition,
            "run_id":"-".join([phase, case, harness, method, condition])}


discovery = [job(case, harness) for case in development for harness in harnesses]
discovery += [job("orders_export", harness, condition=condition) for condition in ("clean", "nodrift") for harness in harnesses]
methods = [job(case, harness, "stateforge", phase="development") for case in development for harness in harnesses]
methods += [job("orders_export", harness, "recap", phase="development") for harness in harnesses]
confirmatory = []
for case_index, case in enumerate(validation):
    for harness_index, harness in enumerate(harnesses):
        order = ["native", "stateforge"] if (case_index+harness_index)%2 == 0 else ["stateforge", "native"]
        confirmatory.extend(job(case, harness, method, phase="validation") for method in order)

for name, queue in (("discovery-native", discovery), ("development-methods", methods), ("validation", confirmatory)):
    path = root / "experiments" / (name + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(queue, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(name, len(queue))
