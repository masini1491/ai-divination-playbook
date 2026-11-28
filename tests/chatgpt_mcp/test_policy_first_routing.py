"""No-randomness policy-first routing regression and MCP execution contracts."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[2] / "integrations" / "chatgpt-mcp"
sys.path.insert(0, str(BASE))

from policy_first_routing import routing_identity, route_from_policy
from auto_routing import execute_auto_route
from chunk_plan import plan_chunks
from batch_cast import validate_batch, BatchClarificationRequired, execute_batch, _stable_hash
from policy_adapter import _bundle
import app as service


def decision(method="tarot", function="psychology_comparison", basis="policy_routing",
             completion=False, horizon=False):
    identity = routing_identity()
    return {"source_commit": identity["source_commit"],
            "policy_sha256": identity["policy_sha256"],
            "selected_method": method, "judgment_function": function,
            "selection_basis": basis, "has_completion_rule": completion,
            "has_horizon": horizon}


class FakeBridge:
    def __init__(self):
        self.calls = []

    def draw_tarot(self, count):
        self.calls.append(("tarot", count))
        return {"test": "tarot"}

    def cast_meihua(self):
        self.calls.append(("meihua",))
        return {"test": "meihua"}

    def cast_liuyao(self):
        self.calls.append(("liuyao",))
        return {"test": "liuyao"}


class PolicyFirstRoutingTests(unittest.TestCase):
    def test_read_full_verified_manual_with_pinned_identity(self):
        pack = _bundle()
        p = service.get_routing_policy()
        owner = pack["owners"]["METHOD_ROUTING.md"]
        self.assertEqual(p["text"], owner["content"])
        self.assertEqual(p["policy_sha256"], owner["sha256"])
        self.assertEqual(p["source_commit"], pack["source_commit"])
        self.assertTrue(p["complete"])
        self.assertGreater(len(p["text"]), 8000)

    def test_policy_first_methods_not_server_keyword_classification(self):
        for method, function, question_id in (
            ("tarot", "psychology_comparison", "q_0123456789abcdef"),
            ("meihua", "process_evolution", "q_fedcba9876543210"),
            ("liuyao", "outcome_completion", "q_0011223344556677"),
        ):
            with self.subTest(method=method):
                d = decision(method, function, completion=method == "liuyao",
                             horizon=method == "liuyao")
                p = route_from_policy(question_id, d)
                self.assertEqual(p["status"], "ready")
                self.assertEqual(p["selected_method"], method)
                self.assertEqual(p["routing_source"], "client_canonical_policy_read")
                self.assertEqual(len(p["route_request_sha256"]), 64)

    def test_opaque_id_does_not_affect_method_selection(self):
        # Only the explicit decision controls the selected method.
        p = route_from_policy("q_0123456789abcdef", decision("tarot"))
        self.assertEqual(p["selected_method"], "tarot")
        self.assertEqual(p["selection_reason"], "policy_routing")

    def test_explicit_method_override_and_no_auto_fallback(self):
        p = route_from_policy(
            "q_0123456789abcdef",
            decision("tarot", "outcome_completion", "user_method_override"))
        self.assertEqual((p["status"], p["selected_method"]), ("ready", "tarot"))
        bad = route_from_policy("q_0123456789abcdef",
                                decision("astrology", "unclear", "user_method_override"))
        self.assertEqual(bad["status"], "unsupported_method")

    def test_invalid_or_stale_source_never_draws(self):
        fake = FakeBridge()
        for key, value in (("source_commit", "0" * 40),
                           ("policy_sha256", "0" * 64),
                           ("selected_method", "ziwei"),
                           ("selected_method", ["tarot"])):
            with self.subTest(key=key, value=value):
                d = decision()
                d[key] = value
                p = route_from_policy("q_0123456789abcdef", d)
                self.assertNotEqual(p["status"], "ready")
                self.assertEqual(execute_auto_route(p, lambda: fake), p)
        self.assertEqual(fake.calls, [])

    def test_inconsistent_function_and_bad_flags_never_draw(self):
        fake = FakeBridge()
        bad = [
            decision("tarot", "process_evolution"),
            decision("meihua", "unclear"),
            decision("liuyao", "outcome_completion", completion=False, horizon=True),
            decision("liuyao", "outcome_completion", completion=True, horizon=False),
            {**decision(), "has_horizon": "true"},
            {**decision(), "unexpected": True},
            {**decision(), "selection_basis": "model_guessed"},
        ]
        for d in bad:
            with self.subTest(d=d):
                p = route_from_policy("q_0123456789abcdef", d)
                self.assertIn(p["status"], {"invalid_input", "needs_clarification"})
                execute_auto_route(p, lambda: fake)
        self.assertEqual(fake.calls, [])

    def test_opaque_ids_reject_text_contacts_and_bad_format(self):
        for question_id in ("", "https://example.com", "請聯繫0912345678",
                            "q_0123", "q_0123456789abcdeG", "q_" + "a" * 33):
            p = route_from_policy(question_id, decision())
            self.assertEqual(p["status"], "invalid_input")

    def test_single_service_uses_fake_bridge_once(self):
        fake = FakeBridge()
        with patch.object(service, "_bridge", lambda: fake):
            cast = service.policy_divination("q_0123456789abcdef", decision())
            missing = service.policy_divination(
                "q_0123456789abcdef",
                decision("liuyao", "outcome_completion", completion=True))
        self.assertEqual(cast["status"], "cast_completed")
        self.assertEqual(cast["selected_method"], "tarot")
        self.assertEqual(missing["status"], "needs_clarification")
        self.assertEqual(fake.calls, [("tarot", 3)])

    def test_batch_requires_policy_decision_and_has_no_legacy_autoroute(self):
        items = [
            {"question_id": "q_0123456789abcdef",
             "route_decision": decision()},
            {"question_id": "q_fedcba9876543210",
             "route_decision": decision("meihua", "process_evolution")},
        ]
        plans = validate_batch(items, policy_first=True)
        self.assertEqual([x["plan"]["selected_method"] for x in plans], ["tarot", "meihua"])
        self.assertEqual(plan_chunks(items, policy_first=True)["routing_mode"], "policy-first-v1")
        bad = [{**items[0], "method_override": "auto"}]
        with self.assertRaisesRegex(ValueError, "POLICY_FIRST_ROUTE_REQUIRED"):
            validate_batch(bad, policy_first=True)
        with self.assertRaisesRegex(ValueError, "POLICY_FIRST_ROUTE_REQUIRED"):
            validate_batch([{"question_id": "q_0123456789abcdef"}], policy_first=True)
        with self.assertRaisesRegex(ValueError, "POLICY_FIRST_API_REQUIRED"):
            validate_batch(items, policy_first=False)
        with self.assertRaisesRegex(ValueError, "POLICY_FIRST_ROUTE_REQUIRED"):
            validate_batch([{**items[0], "question_summary": "private text"}], policy_first=True)
        with self.assertRaisesRegex(ValueError, "invalid_opaque_question_id"):
            validate_batch([{**items[0], "question_id": "private text"}], policy_first=True)

    def test_chunk_keeps_exact_decision_and_digest_unchanged(self):
        items = [
            {"question_id": "q_0123456789abcdef",
             "route_decision": decision()},
            {"question_id": "q_fedcba9876543210",
             "route_decision": decision("liuyao", "outcome_completion", completion=True, horizon=True)},
        ]
        plan = plan_chunks(items, chunk_size=1, policy_first=True)
        self.assertEqual(plan["status"], "planned_no_cast")
        self.assertIn("Call policy_batch_divination", plan["instructions"])
        self.assertNotIn("Call batch_divination", plan["instructions"])
        self.assertEqual(plan["chunk_count"], 2)
        for index, ch in enumerate(plan["chunks"]):
            self.assertEqual(ch["items"][0]["route_decision"], items[index]["route_decision"])
            self.assertEqual(ch["items"][0]["question_id"], items[index]["question_id"])
            self.assertNotIn("question_summary", str(ch["items"][0]))
            self.assertNotIn("method_override", ch["items"][0])
            self.assertEqual(ch["request_sha256"], _stable_hash(ch["items"]))
            self.assertEqual(validate_batch(ch["items"], policy_first=True)[0]["plan"]["status"], "ready")
        mismatch = execute_batch(items[:1], lambda: FakeBridge(),
                                 expected_request_sha256="0" * 64, policy_first=True)
        self.assertEqual(mismatch["reason_code"], "CHUNK_REQUEST_DIGEST_MISMATCH")
        self.assertIs(mismatch["cast_executed"], False)

    def test_seven_reported_invalid_inputs_and_four_city_plan(self):
        import json
        from policy_adapter import get_policy_owner
        from auto_routing import FUNCTION_METHOD
        from policy_errors import PolicyInputError

        p = service.get_routing_policy()
        contract = p["client_contract"]
        self.assertEqual(contract["judgment_function_method_map"], FUNCTION_METHOD)
        self.assertEqual(
            contract["route_decision_schema"]["properties"]["judgment_function"]["enum"],
            ["outcome_completion", "process_evolution", "psychology_comparison", "unclear"])
        self.assertEqual(contract["batch_limits"]["max_items"], 12)
        self.assertEqual(contract["batch_limits"]["max_chunk_size"], 4)
        self.assertEqual(contract["policy_batch_item_schema"]["required"],
                         ["question_id", "route_decision"])

        # Real world failed reading of canonical owner: all 4 cases should
        # now expose actionable field + expected without echoing values.
        for method, owner, max_chars, field in (
                ("tarot", "TAROT.md", 24000, "max_chars"),
                ("Tarot", "TAROT.md", 12000, "method"),
                ("tarot", "TAROT", 12000, "owner"),
                ("Tarot", "TAROT", 12000, "method")):
            with self.subTest(method=method, owner=owner, max_chars=max_chars):
                answer = service.get_interpretation_policy(method, owner, max_chars=max_chars)
                self.assertEqual(answer["status"], "invalid_input")
                self.assertEqual(answer["field"], field)
                self.assertIs(answer["cast_executed"], False)
        good = service.get_interpretation_policy("tarot", "TAROT.md", max_chars=12000)
        self.assertTrue(good["complete"])

        bad_decision = decision("tarot", "comparison", completion=True, horizon=True)
        four = [
            {"question_id": f"q_{i:016x}", "route_decision": bad_decision,
             "tarot_count": count}
            for i, count in enumerate((6, 3, 3, 2), start=1)
        ]
        fake = FakeBridge()
        for attempt in (four, four[:1]):
            with self.subTest(number_of_items=len(attempt)):
                response = service.policy_plan_batch_chunks(attempt, chunk_size=2)
                self.assertEqual(response["status"], "invalid_input")
                self.assertEqual(response["reason_code"], "invalid_route_function_or_basis")
                self.assertEqual(response["item_index"], 0)
                self.assertEqual(response["field"],
                                 "items[0].route_decision.judgment_function")
                self.assertIn("psychology_comparison", response["expected"])
                self.assertFalse(response["cast_executed"])
        single = service.policy_divination(four[0]["question_id"], bad_decision, 6)
        self.assertEqual(single["reason_code"], "invalid_route_function_or_basis")
        self.assertEqual(single["field"], "route_decision.judgment_function")
        self.assertFalse(single["cast_executed"])

        valid = [{**item, "route_decision": decision(
            "tarot", "psychology_comparison", completion=True, horizon=True)}
                 for item in four]
        planned = service.policy_plan_batch_chunks(valid, chunk_size=4)
        self.assertEqual(planned["status"], "planned_no_cast")
        self.assertEqual(planned["total_items"], 4)
        self.assertEqual([x["tarot_count"] for x in planned["chunks"][0]["items"]],
                         [6, 3, 3, 2])
        self.assertEqual(planned["chunks"][0]["request_sha256"],
                         _stable_hash(planned["chunks"][0]["items"]))
        # Inject a rejected extra field, duplicate and digest mismatch.
        extra = service.policy_plan_batch_chunks(
            [{**valid[0], "question_summary": ""}])
        self.assertEqual(extra["reason_code"], "POLICY_FIRST_ROUTE_REQUIRED")
        self.assertEqual(extra["field"], "items[0].question_summary")
        for batch, keyword in ((valid * 4, "BATCH_ITEM_LIMIT_EXCEEDED"),
                               ([valid[0], valid[0]], "duplicate_question_id")):
            response = service.policy_plan_batch_chunks(batch)
            self.assertEqual(response["reason_code"], keyword)
            self.assertFalse(response["cast_executed"])
        with patch.object(service, "_bridge", lambda: fake):
            mismatch = service.policy_batch_divination(
                planned["chunks"][0]["items"], expected_request_sha256="0" * 64)
        self.assertEqual(mismatch["reason_code"], "CHUNK_REQUEST_DIGEST_MISMATCH")
        self.assertEqual(fake.calls, [])

    def test_bad_second_batch_item_blocks_every_cast(self):
        items = [
            {"question_id": "q_0123456789abcdef", "route_decision": decision()},
            {"question_id": "q_fedcba9876543210",
             "route_decision": decision("liuyao", "outcome_completion", completion=True)},
        ]
        fake = FakeBridge()
        with self.assertRaises(BatchClarificationRequired):
            execute_batch(items, lambda: fake, policy_first=True)
        self.assertEqual(fake.calls, [])

    def test_policy_request_hash_binds_opaque_id_without_question_text(self):
        first = route_from_policy("q_0123456789abcdef", decision())
        second = route_from_policy("q_fedcba9876543210", decision())
        self.assertNotEqual(first["route_request_sha256"], second["route_request_sha256"])
        self.assertNotIn("question_summary", str(first))
        self.assertEqual(first["question_id"], "q_0123456789abcdef")

    def test_policy_integrity_fail_closed_before_rng(self):
        fake = FakeBridge()
        with patch("policy_first_routing._bundle", side_effect=RuntimeError("POLICY_DIGEST_MISMATCH")):
            with self.assertRaisesRegex(RuntimeError, "POLICY_DIGEST_MISMATCH"):
                service.policy_divination("q_0123456789abcdef", decision())
        self.assertEqual(fake.calls, [])


if __name__ == "__main__":
    unittest.main()
