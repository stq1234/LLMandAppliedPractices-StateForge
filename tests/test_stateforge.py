import unittest
import json

from stateforge.state import InvalidUpdate, State
from stateforge.prompt import inject_chat, inject_anthropic


class StateTests(unittest.TestCase):
    def test_replacement_invalidates_transitive_plans_but_preserves_facts(self):
        first = State().apply({"operations": [
            {"op":"upsert", "id":"format", "entity":"export", "slot":"format", "value":"csv", "text":"Use CSV", "quote":"Use CSV"},
            {"op":"upsert", "id":"stable", "entity":"export", "slot":"ties", "value":True, "text":"Preserve ties", "quote":"Preserve ties"},
        ]}, "Use CSV. Preserve ties.", [])
        events = [{"id":"a1", "text":"Use csv.writer in render.py; reuse that writer in the CLI. The CSV file exists."}]
        second = first.apply({"operations":[
            {"op":"upsert", "id":"format", "entity":"export", "slot":"format", "value":"jsonl", "text":"Use JSONL", "quote":"Use JSONL"}
        ], "derived":[
            {"id":"writer", "text":"Use csv.writer", "supports":["format@1"], "artifact_refs":["render.py:write"], "evidence":{"event_id":"a1", "quote":"Use csv.writer in render.py"}},
            {"id":"cli", "text":"Reuse writer in CLI", "supports":["writer@1"], "artifact_refs":["cli.py:main"], "evidence":{"event_id":"a1", "quote":"reuse that writer in the CLI"}},
        ], "observations":[{"text":"CSV file exists", "evidence":{"event_id":"a1", "quote":"The CSV file exists"}}]}, "Use JSONL", events)
        self.assertEqual(second.requirements["format"]["version"], 2)
        self.assertEqual(second.requirements["stable"], first.requirements["stable"])
        self.assertEqual({x["ref"] for x in second.invalidated}, {"format@1", "writer@1", "cli@1"})
        self.assertFalse(second.derived)
        self.assertEqual(len(second.needs_review), 2)
        self.assertEqual(len(second.observations), 1)
        self.assertEqual(first.requirements["format"]["value"], "csv")

    def test_invalid_binding_is_atomic_and_recreated_slot_does_not_revive_old_version(self):
        state = State().apply({"operations":[{"op":"upsert", "id":"ttl", "entity":"cache", "slot":"ttl", "value":30, "text":"Cache TTL 30", "quote":"Cache TTL 30"}]}, "Cache TTL 30", [])
        before = state.as_dict()
        with self.assertRaises(InvalidUpdate):
            state.apply({"operations":[{"op":"upsert", "id":"ttl", "entity":"request", "slot":"timeout", "value":5, "text":"Timeout 5", "quote":"Timeout 5"}]}, "Timeout 5", [])
        self.assertEqual(state.as_dict(), before)
        removed = state.apply({"operations":[{"op":"remove", "id":"ttl", "quote":"Remove cache TTL"}]}, "Remove cache TTL", [])
        restored = removed.apply({"operations":[{"op":"upsert", "id":"ttl", "entity":"cache", "slot":"ttl", "value":30, "text":"Cache TTL 30", "quote":"Cache TTL 30"}]}, "Cache TTL 30", [])
        self.assertEqual(restored.requirements["ttl"]["version"], 2)

    def test_revised_implementation_plan_invalidates_old_dependents(self):
        state = State().apply({"operations":[{"op":"upsert", "id":"r", "entity":"output", "slot":"order", "value":"stable", "text":"Keep stable order", "quote":"Keep stable order"}]}, "Keep stable order", [])
        state = state.apply({"derived":[
            {"id":"sort", "text":"Use merge sort", "supports":["r@1"], "evidence":{"event_id":"a", "quote":"merge sort"}},
            {"id":"wrapper", "text":"Wrap merge sort", "supports":["sort@1"], "evidence":{"event_id":"a", "quote":"wrapper"}},
        ]}, "Continue", [{"id":"a", "text":"merge sort with wrapper"}])
        updated = state.apply({"derived":[{"id":"sort", "text":"Use built-in stable sorting", "supports":["r@1"], "evidence":{"event_id":"b", "quote":"built-in stable sorting"}}]}, "Continue", [{"id":"b", "text":"Use built-in stable sorting"}])
        self.assertEqual(updated.derived["sort"]["version"], 2)
        self.assertNotIn("wrapper", updated.derived)
        self.assertEqual(updated.requirements, state.requirements)

    def test_transport_escaping_and_optional_annotation_rejection(self):
        state = State().apply({"operations":[{"op":"upsert", "id":"fmt", "entity":"export", "slot":"format", "value":"csv", "text":"CSV", "quote":"CSV"}]}, "CSV", [])
        event = {"id":"tool", "text":json.dumps({"role":"tool", "content":"--- files ---\n/a.jsonl\n/b.json\ntest_export (tests.Export.test_export) ... ok"})}
        updated = state.apply({
            "operations":[{"op":"upsert", "id":"fmt", "entity":"export", "slot":"format", "value":"jsonl", "text":"JSONL", "quote":"JSONL"}],
            "observations":[
                {"text":"Two files observed", "evidence":{"event_id":"tool", "quote":"--- files ---\n/a.jsonl\n/b.json"}},
                {"text":"Export test passed", "evidence":{"event_id":"tool", "quote":"test_export ... ok"}},
            ],
        }, "JSONL", [event])
        self.assertEqual(updated.requirements["fmt"]["value"], "jsonl")
        self.assertEqual(len(updated.observations), 1)
        self.assertEqual(len(updated.rejected_annotations), 1)
        self.assertEqual(updated.rejected_annotations[0]["reason"], "unsupported_quotation")
        self.assertEqual(state.requirements["fmt"]["value"], "csv")

    def test_failed_update_preserves_questions_and_clears_turn_local_invalidation(self):
        state = State(open_questions=["Which target?"], invalidated=[{"ref":"old@1"}])
        fallback = state.failed_update("Tracker unavailable")
        self.assertEqual(fallback.open_questions, ["Which target?", "Tracker unavailable"])
        self.assertEqual(fallback.invalidated, [])
        self.assertEqual(state.invalidated, [{"ref":"old@1"}])

    def test_user_clause_boundary_is_canonicalized_without_accepting_paraphrase(self):
        text = "Include only orders whose status is paid, sort newest first."
        operation = {"op":"upsert", "id":"paid", "entity":"orders", "slot":"filter", "value":"paid", "text":"Only paid orders", "quote":"Include only orders whose status is paid."}
        state = State().apply({"operations":[operation]}, text, [])
        self.assertEqual(state.requirements["paid"]["quote"], "Include only orders whose status is paid")
        operation["quote"] = "Export all paid orders."
        with self.assertRaises(InvalidUpdate):
            State().apply({"operations":[operation]}, text, [])


class PromptTests(unittest.TestCase):
    def test_chat_injection_is_temporary_and_preserves_tool_pair(self):
        original = {"messages":[{"role":"system", "content":"Native instructions"}, {"role":"user", "content":"Change sort"}, {"role":"assistant", "tool_calls":[{"id":"c1"}]}, {"role":"tool", "tool_call_id":"c1", "content":"Done"}]}
        sent = inject_chat(original, "STATE", "Change sort")
        self.assertEqual(sent["messages"][-2:], original["messages"][-2:])
        self.assertEqual(sum(x.get("content") == "Change sort" for x in sent["messages"]), 1)
        self.assertNotIn("STATE", str(original))
        next_request = inject_chat(original, "NEW_STATE", "Change sort")
        self.assertEqual(sum(x.get("content") == "NEW_STATE" for x in next_request["messages"]), 1)
        self.assertFalse(any(x.get("content") == "STATE" for x in next_request["messages"]))

    def test_anthropic_preserves_native_tool_result_blocks(self):
        original = {"messages":[{"role":"user", "content":"Change format"}, {"role":"assistant", "content":[{"type":"tool_use", "id":"t1", "name":"read", "input":{}}]}, {"role":"user", "content":[{"type":"tool_result", "tool_use_id":"t1", "content":"file"}]}]}
        sent = inject_anthropic(original, "STATE", "Change format")
        self.assertEqual(sent["messages"][-2:], original["messages"][-2:])
        self.assertEqual(sent["messages"][0]["content"][-1]["text"], "Change format")
        self.assertEqual(original["messages"][0]["content"], "Change format")


if __name__ == "__main__":
    unittest.main()
