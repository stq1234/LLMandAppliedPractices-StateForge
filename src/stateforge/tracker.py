"""Model-based extraction; state validity is owned by the deterministic store."""
import json
import time
import urllib.request

from .state import InvalidUpdate


TRACKER_PROMPT = '''Maintain current requirements and their dependencies for an ongoing coding task.
You are not the coding agent. Use only the provided public history; never invent future requirements.
Preserve requirements untouched by the current message. Bind values to their exact entity and slot.
User instructions and output/interface constraints are requirements. Assistant implementation choices
are derived items, never user requirements. Observed files and test outputs are historical facts;
changing a requirement does not mean its implementation has changed.

Output one JSON object, without markdown:
{
 "operations": [
   {"op":"upsert", "id":"stable_tracker_generated_id", "entity":"entity", "slot":"parameter",
    "value":"current value", "text":"complete atomic requirement", "kind":"behavior or format",
    "quote":"exact substring from CURRENT USER MESSAGE"},
   {"op":"remove", "id":"existing_requirement_id", "quote":"exact current-user substring"}
 ],
 "derived": [
   {"id":"stable_plan_id", "text":"explicit previously expressed plan or implementation choice",
    "supports":["requirement_id@version"],
    "artifact_refs":["relative/path.py:symbol"],
    "evidence":{"event_id":"public event ID","quote":"exact substring of that event text"}}
 ],
 "observations":[{"text":"observed fact", "evidence":{"event_id":"ID","quote":"exact substring"}}],
 "review_resolutions":[{"artifact":"relative/path.py:symbol", "evidence":{"event_id":"ID","quote":"exact verification observation"}}],
 "open_questions":[]
}
Use an existing requirement ID when replacing its value, entity and slot stay the same.
Do not remove and recreate an unrelated requirement merely because it has the same numeric value.
Supports for previous plans must cite the PREVIOUS STATE versions, including versions the new message
now invalidates. A plan may support another plan listed earlier. The store will propagate invalidation.
Requirements absent from operations are preserved automatically. Empty arrays are valid.
Quote a contiguous literal clause. If the source continues with a comma, omit
terminal sentence punctuation instead of changing the comma to a period.
Never abbreviate or paraphrase words inside the quotation.
Do not claim a repair from an intended action. A review resolution needs an observed verification.
Keep the state concise and semantically complete. No redundant restatement of unchanged entries.
'''


def parse_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    result = json.loads(text)
    if not isinstance(result, dict):
        raise InvalidUpdate("Tracker response must be an object")
    return result


class Tracker:
    def __init__(self, key, endpoint, model, record):
        self.key = key
        self.endpoint = endpoint
        self.model = model
        self.record = record

    def recap(self, previous_summary, user_text, public_events):
        body = {"model": self.model, "stream": False, "messages": [
            {"role":"system", "content":"Summarize the ongoing coding task for the next agent step. Use only the previous summary, new public events and current user message. Include what the user currently wants, work already done, and useful implementation context. Update the summary when the user changes a request. Do not solve the task or invent future instructions. Return concise plain prose."},
            {"role":"user", "content":json.dumps({"previous_summary":previous_summary, "new_public_events":public_events, "current_user_message":user_text}, ensure_ascii=False)},
        ]}
        started = time.monotonic()
        request = urllib.request.Request(self.endpoint, data=json.dumps(body).encode(), headers={"Content-Type":"application/json", "Authorization":"Bearer " + self.key})
        with urllib.request.urlopen(request) as response:
            answer = json.load(response)
        self.record("recap_call", {"request":body, "response":answer, "seconds":time.monotonic()-started})
        return answer["choices"][0]["message"].get("content", "")

    def update(self, state, user_text, public_events, *, invalidate_derived=True):
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": TRACKER_PROMPT},
                {"role": "user", "content": json.dumps({
                    "previous_state": state.as_dict(),
                    "new_public_events": public_events,
                    "current_user_message": user_text,
                }, ensure_ascii=False)},
            ],
            "stream": False,
        }
        started = time.monotonic()
        request = urllib.request.Request(self.endpoint, data=json.dumps(body).encode(), headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + self.key,
        })
        with urllib.request.urlopen(request) as response:
            answer = json.load(response)
        self.record("tracker_call", {"request": body, "response": answer, "seconds": time.monotonic()-started})
        content = answer["choices"][0]["message"].get("content", "")
        delta = parse_json(content)
        result = state.apply(delta, user_text, public_events, invalidate_derived=invalidate_derived)
        self.record("state_update", {"delta": delta, "state": result.as_dict()})
        return result
