"""Transactional requirement updates and deterministic dependency invalidation.

The store never reads benchmark annotations, modifies code, or infers that a
requested change has already happened in the environment.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import json


class InvalidUpdate(ValueError):
    pass


def evidence_matches(quote, text):
    """Match a contiguous quotation in the event or its decoded string fields.

    Public messages are serialized for transport. JSON escaping must not make
    a literal multiline tool result impossible to quote. Paraphrases and
    elisions still fail this check.
    """
    if not isinstance(quote, str) or not isinstance(text, str) or not quote:
        return False
    if quote in text:
        return True
    try:
        value = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return False
    if isinstance(value, str):
        return evidence_matches(quote, value)
    if isinstance(value, dict):
        values = value.values()
    elif isinstance(value, list):
        values = value
    else:
        return False
    return any(evidence_matches(quote, item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)) for item in values)


def user_quote(quote, text):
    """Resolve a literal user clause, allowing its terminal punctuation to drop.

    A tracker may put a period after a clause that continues with a comma in
    the source. Store the actual contiguous clause, never the invented period.
    Internal paraphrases, omissions, and changed words remain invalid.
    """
    if not isinstance(quote, str) or not quote:
        return None
    if quote in text:
        return quote
    clause = quote.rstrip(" \t\r\n.,;:!?，。；：！？")
    if clause and clause != quote and clause in text:
        return clause
    return None


@dataclass
class State:
    revision: int = 0
    requirements: dict = field(default_factory=dict)
    derived: dict = field(default_factory=dict)
    observations: list = field(default_factory=list)
    invalidated: list = field(default_factory=list)
    needs_review: list = field(default_factory=list)
    open_questions: list = field(default_factory=list)
    versions: dict = field(default_factory=dict)
    rejected_annotations: list = field(default_factory=list)

    def as_dict(self):
        return deepcopy(self.__dict__)

    @staticmethod
    def ref(item):
        return f"{item['id']}@{item['version']}"

    def apply(self, delta: dict, user_text: str, public_events: list, *, invalidate_derived=True):
        """Return an updated copy; a rejected delta leaves this state unchanged."""
        result = deepcopy(self)
        result.revision += 1
        result.invalidated = []
        result.rejected_annotations = []
        result.open_questions = list(delta.get("open_questions", []))
        old_requirements = deepcopy(result.requirements)
        event_text = {event["id"]: event["text"] for event in public_events}
        for operation in delta.get("operations", []):
            kind = operation.get("op")
            identity = operation.get("id")
            quote = user_quote(operation.get("quote", ""), user_text)
            if not isinstance(identity, str) or not identity or quote is None:
                raise InvalidUpdate("Requirement updates need an ID and an exact current-user quotation")
            if kind == "remove":
                if identity not in result.requirements:
                    raise InvalidUpdate(f"Unknown removal: {identity}")
                previous = result.requirements.pop(identity)
                result.invalidated.append({"ref": self.ref(previous), "text": previous["text"], "cause": "user_removed", "quote": quote})
            elif kind == "upsert":
                if identity in result.derived:
                    raise InvalidUpdate("A requirement and a derived item cannot share an ID")
                required = ("entity", "slot", "value", "text")
                if any(k not in operation for k in required):
                    raise InvalidUpdate("An upsert needs entity, slot, value and text")
                previous = result.requirements.get(identity)
                if previous and (previous["entity"], previous["slot"]) != (operation["entity"], operation["slot"]):
                    raise InvalidUpdate("An existing requirement cannot silently change its entity or slot")
                content = {k: deepcopy(operation[k]) for k in required}
                if previous and all(previous[k] == content[k] for k in required):
                    continue
                if previous:
                    result.invalidated.append({"ref": self.ref(previous), "text": previous["text"], "cause": "user_replaced", "quote": quote})
                version = result.versions.get(identity, 0) + 1
                result.versions[identity] = version
                result.requirements[identity] = dict(content, id=identity, version=version, quote=quote, kind=operation.get("kind", "behavior"))
            else:
                raise InvalidUpdate(f"Unknown operation: {kind}")

        # Plans were made before the new user edit. Bind them to the versions
        # that existed then, so the same transaction can invalidate them.
        known_refs = {self.ref(x) for x in old_requirements.values()} | {self.ref(x) for x in self.derived.values()}
        for item in delta.get("derived", []):
            identity = item.get("id")
            supports = item.get("supports", [])
            evidence = item.get("evidence", {})
            quote = evidence.get("quote", "")
            if not identity or not supports or any(ref not in known_refs for ref in supports):
                result.rejected_annotations.append({"section":"derived", "id":identity, "reason":"unsupported_version_reference"})
                continue
            if identity in result.requirements:
                result.rejected_annotations.append({"section":"derived", "id":identity, "reason":"requirement_id_collision"})
                continue
            if not evidence_matches(quote, event_text.get(evidence.get("event_id"), "")):
                result.rejected_annotations.append({"section":"derived", "id":identity, "reason":"unsupported_quotation", "evidence":evidence})
                continue
            prior = result.derived.get(identity)
            if prior and (prior["text"], prior["supports"]) == (item["text"], supports):
                continue
            if prior:
                ref = self.ref(prior)
                result.invalidated.append({"ref":ref, "text":prior["text"], "cause":"derived_replaced"})
                for artifact in prior.get("artifact_refs", []):
                    review = {"artifact":artifact, "cause":ref, "status":"needs_review"}
                    if review not in result.needs_review:
                        result.needs_review.append(review)
            version = result.versions.get(identity, 0) + 1
            result.versions[identity] = version
            new_item = dict(deepcopy(item), version=version)
            result.derived[identity] = new_item
            known_refs.add(self.ref(new_item))

        invalid_refs = {item["ref"] for item in result.invalidated}
        if invalidate_derived:
            pending = True
            while pending:
                pending = False
                for identity, item in list(result.derived.items()):
                    causes = sorted(invalid_refs.intersection(item["supports"]))
                    if causes:
                        ref = self.ref(item)
                        result.invalidated.append({"ref": ref, "text": item["text"], "cause": "depends_on:" + ",".join(causes)})
                        invalid_refs.add(ref)
                        for artifact in item.get("artifact_refs", []):
                            review = {"artifact": artifact, "cause": ref, "status": "needs_review"}
                            if review not in result.needs_review:
                                result.needs_review.append(review)
                        del result.derived[identity]
                        pending = True

        for observation in delta.get("observations", []):
            evidence = observation.get("evidence", {})
            quote = evidence.get("quote", "")
            if not evidence_matches(quote, event_text.get(evidence.get("event_id"), "")):
                result.rejected_annotations.append({"section":"observations", "reason":"unsupported_quotation", "evidence":evidence})
                continue
            if observation not in result.observations:
                result.observations.append(deepcopy(observation))

        # Historical observations remain historical facts. Only a concrete new
        # observation may mark a review item checked, never a requirement edit.
        for resolution in delta.get("review_resolutions", []):
            evidence = resolution.get("evidence", {})
            quote = evidence.get("quote", "")
            if not evidence_matches(quote, event_text.get(evidence.get("event_id"), "")):
                result.rejected_annotations.append({"section":"review_resolutions", "reason":"unsupported_quotation", "evidence":evidence})
                continue
            for review in result.needs_review:
                if review["artifact"] == resolution.get("artifact"):
                    review["status"] = "observed_checked"
                    review["evidence"] = evidence

        active_refs = {self.ref(x) for x in result.requirements.values()} | {self.ref(x) for x in result.derived.values()}
        if invalidate_derived:
            for item in result.derived.values():
                if any(ref not in active_refs for ref in item["supports"]):
                    raise InvalidUpdate("Dangling dependency after state update")
        slots = [(item["entity"], item["slot"]) for item in result.requirements.values()]
        if len(slots) != len(set(slots)):
            raise InvalidUpdate("Two active requirements occupy the same entity/slot")
        return result

    def failed_update(self, message):
        result = deepcopy(self)
        result.invalidated = []
        result.rejected_annotations = []
        if message not in result.open_questions:
            result.open_questions.append(message)
        return result

    def render(self):
        payload = {
            "state_revision": self.revision,
            "active_requirements": list(self.requirements.values()),
            "active_derived_items": list(self.derived.values()),
            "invalidated_this_turn": self.invalidated,
            "implementation_needs_review": [x for x in self.needs_review if x["status"] == "needs_review"],
            "open_questions": self.open_questions,
        }
        return (
            "<stateforge_current_state>\n"
            "This is a fallible estimate of the current task state from the public conversation. "
            "Follow the user's explicit instructions if they conflict with this estimate. "
            "Invalidated items are historical reasons to recheck implementation, not active requirements. "
            "A requirement change does not mean files were already changed. Inspect affected code and preserve independent requirements.\n"
            + json.dumps(payload, ensure_ascii=False, indent=2)
            + "\n</stateforge_current_state>"
        )
