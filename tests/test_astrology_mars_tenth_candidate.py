from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import astrology_reading_pipeline as exact
from tools import astrology_typed_reading_pipeline as typed
from tools.astrology_evidence_selector import AstrologyEvidenceSelectionError, select_evidence
from tools.astrology_interpretation_handoff import (
    MARS_TENTH_CLAIM, MARS_TENTH_CLAIM_TYPE, MARS_TENTH_REGISTRY, MARS_TENTH_UNSUPPORTED,
    build_handoff,
)
from tools.astrology_orchestrator import run_request
from tools.astrology_output_guard import ATTESTATION_KEYS

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "references/astrology/mars_tenth_house_transit_claim_family_registry.json"
READING = {
    "schema_name": "astrology_reading_request", "schema_version": "1.0.0",
    "reading_mode": "transit", "subject_ref": "AST470-synthetic",
    "birth": {"local_datetime": "1992-04-15T01:00:00", "birth_time_certainty": "exact",
              "house_system": "Placidus",
              "location": {"coordinates": {"latitude": 25.04, "longitude": 121.56,
                                           "timezone_name": "Asia/Taipei"}}},
    "transit": {"start_utc": "2026-12-31T16:00:00Z", "end_utc": "2027-12-31T16:00:00Z",
                "moving_bodies": ["Mars", "Jupiter", "Saturn"], "natal_targets": ["Sun", "Saturn"],
                "aspects": ["conjunction", "square", "opposition"], "include_house_ingresses": True,
                "include_stations": False, "include_ingresses": False},
}
CLAIM_REF = {"registry_record_id": MARS_TENTH_REGISTRY, "claim_id": MARS_TENTH_CLAIM}
QUESTION = {"schema_version": "1.0.0", "question_id": "mars-tenth-candidate", "question": "火星第十宮已驗區間與職業目標反思？"}


def events(run):
    return run["fact_bundles"]["transit"]["facts"]["events"]


def facts(rows):
    return [{"bundle": "transit", "fact_id": r["fact_id"]} for r in rows]


def exact_request(rows, all_rows=None):
    return {**QUESTION, "schema_name": "astrology_interpretation_request",
            "fact_refs": facts(rows if all_rows is None else all_rows),
            "claim_requests": [{**CLAIM_REF, "fact_refs": facts(rows)}]}


def typed_request(body="Mars", *, enter=True, leave=True, boundaries=(9, 10, 11), add_anchor=False):
    a, h, b = boundaries
    base = {"selector_kind": "event", "bundle": "transit", "cardinality": "exactly_one",
            "event_kind": "house_ingress", "moving_body": body}
    fs = []
    if enter:
        fs.append({**base, "selector_id": "entry", "from_house": a, "to_house": h})
    if leave:
        fs.append({**base, "selector_id": "exit", "from_house": h, "to_house": b})
    ids = [x["selector_id"] for x in fs]
    if add_anchor:
        fs.append({**base, "selector_id": "other", "moving_body": "Jupiter", "from_house": 7, "to_house": 8})
    return {**QUESTION, "schema_name": "astrology_typed_evidence_selection_request", "fact_selectors": fs,
            "claim_selectors": [{"selector_id": "reflection", "registry_record_id": MARS_TENTH_REGISTRY,
                                 "claim_type": MARS_TENTH_CLAIM_TYPE, "applies_to_all": ["tenth house"], "fact_selector_ids": ids}]}


def output_draft(rows, reflection_rows, *, text=None, include_reflection=True):
    event_units = [{"text": f"{r['moving_body']}：{r['exact_time_utc']}（UTC），第 {r['from_house']} 宮 → 第 {r['to_house']} 宮。",
                    "fact_refs": facts([r]), "claim_refs": []} for r in rows]
    if include_reflection:
        phrase = json.loads(REGISTRY.read_bytes())["claims"][0]["normalized_statement"]
        event_units.append({"text": text if text is not None else phrase,
                            "fact_refs": facts(reflection_rows), "claim_refs": [CLAIM_REF]})
    return {"schema_name": "astrology_output_draft", "schema_version": "1.0.0", "question_id": QUESTION["question_id"],
            "conclusion": {"text": "以下列出已確認的行運紀錄。", "fact_refs": facts([rows[0]]), "claim_refs": []},
            "evidence": event_units, "pre_send_attestations": {k: True for k in ATTESTATION_KEYS}}


class MarsTenthCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recorded = run_request(READING)
        cls.pair = [r for r in events(cls.recorded) if r.get("moving_body") == "Mars"
                    and r.get("event_kind") == "house_ingress" and 10 in (r.get("from_house"), r.get("to_house"))]
        cls.entry, cls.leave = cls.pair
        cls.other = next(r for r in events(cls.recorded) if r.get("moving_body") == "Jupiter" and r.get("event_kind") == "house_ingress")

    def pipeline(self, lane, run, req, draft):
        module = exact if lane == "exact" else typed
        fn = exact.run_pipeline if lane == "exact" else typed.run_typed_pipeline
        with patch.object(module, "run_request", return_value=run):
            return fn(READING, req, draft, repo_root=ROOT)

    def verify_positive(self, result):
        self.assertEqual("ready_for_user", result["status"])
        handoff = result["stages"]["interpretation_handoff"]
        self.assertEqual(1, len(handoff["selected_claims"]))
        c = handoff["selected_claims"][0]
        self.assertEqual(facts(self.pair), c["fact_refs"])
        self.assertEqual(2, len(c["source_provenance"]))
        out = result["stages"]["user_facing_output"]
        self.assertEqual([CLAIM_REF], out["used_claim_refs"])
        self.assertEqual(2, len(out["source_provenance"][0]["sources"]))
        self.assertIn(c["normalized_statement"], out["rendered_text"])

    def verify_facts_only(self, result):
        self.assertEqual("ready_for_user", result["status"])
        handoff = result["stages"]["interpretation_handoff"]
        self.assertEqual([], handoff["selected_claims"])
        out = result["stages"]["user_facing_output"]
        self.assertEqual([], out["used_claim_refs"])
        self.assertEqual([], out["source_provenance"])
        self.assertIn(MARS_TENTH_UNSUPPORTED, [x["factor"] for x in out["unsupported_factors"]])
        self.assertNotIn("職業目標", out["rendered_text"])

    def test_exact_and_typed_same_bound_claim_and_wording(self):
        x = self.pipeline("exact", self.recorded, exact_request(self.pair), output_draft(self.pair, self.pair))
        y = self.pipeline("typed", self.recorded, typed_request(), output_draft(self.pair, self.pair))
        self.verify_positive(x)
        self.verify_positive(y)
        self.assertEqual(x["rendered_text"], y["rendered_text"])

    def test_missing_exit_omits_optional_reflection_in_both_paths(self):
        alt = deepcopy(self.recorded)
        events(alt).remove(self.leave)
        for lane, req in (("exact", exact_request([self.entry])), ("typed", typed_request())):
            with self.subTest(lane=lane):
                result = self.pipeline(lane, alt, req, output_draft([self.entry], self.pair))
                self.verify_facts_only(result)
                if lane == "typed":
                    provenance = result["stages"]["evidence_selection"]["selection_provenance"]
                    self.assertEqual(["exit"], provenance["absent_mars_tenth_fact_selector_ids"])
                    self.assertEqual(["entry"], [row["selector_id"] for row in provenance["fact_selectors"]])

    def test_missing_both_crossings_preserves_other_selected_fact_in_typed(self):
        alt = deepcopy(self.recorded)
        for row in self.pair:
            events(alt).remove(row)
        self.verify_facts_only(self.pipeline("typed", alt, typed_request(add_anchor=True), output_draft([self.other], self.pair)))

    def test_no_known_fact_is_a_structured_rejection_not_a_claim(self):
        alt = deepcopy(self.recorded)
        for row in self.pair:
            events(alt).remove(row)
        with self.assertRaisesRegex(AstrologyEvidenceSelectionError, "no admitted facts"):
            select_evidence(alt, typed_request(), repo_root=ROOT)

    def test_ordinary_selector_missing_still_rejects(self):
        alt = deepcopy(self.recorded)
        events(alt).remove(self.leave)
        req = typed_request()
        req["claim_selectors"] = []
        with self.assertRaisesRegex(AstrologyEvidenceSelectionError, "expected exactly one match, found 0"):
            select_evidence(alt, req, repo_root=ROOT)

    def test_exact_does_not_bind_other_planet_or_single_reference(self):
        for rows in ([self.other], [self.entry]):
            with self.subTest(rows=rows):
                self.verify_facts_only(self.pipeline("exact", self.recorded, exact_request(rows), output_draft(rows, self.pair)))

    def test_pair_from_wrong_planet_is_not_admitted_in_either_lane(self):
        alt = deepcopy(self.recorded)
        changed = [next(x for x in events(alt) if x["fact_id"] == r["fact_id"]) for r in self.pair]
        for row in changed:
            row["moving_body"] = "Jupiter"
        for lane, req in (("exact", exact_request(changed)), ("typed", typed_request("Jupiter"))):
            with self.subTest(lane=lane):
                self.verify_facts_only(self.pipeline(lane, alt, req, output_draft(changed, changed)))

    def test_same_refs_do_not_authorize_unverified_chart_variants(self):
        cases = [
            ("unknown time", lambda run: run["normalized_request"]["birth"].update(birth_time_certainty="unknown")),
            ("missing cusp", lambda run: run["fact_bundles"]["natal"]["facts"]["houses"].pop()),
            ("mixed subject", lambda run: run["fact_bundles"]["transit"].update(subject_ref="other")),
            ("changed window", lambda run: run["normalized_request"]["transit"].update(end_utc="2027-10-01T00:00:00Z")),
            ("wrong cusp", lambda run: next(x for x in events(run) if x["fact_id"] == self.entry["fact_id"]).update(cusp_longitude_deg=150)),
            ("retrograde exit", lambda run: next(x for x in events(run) if x["fact_id"] == self.leave["fact_id"]).update(motion_direction="retrograde")),
            ("unverified provider", lambda run: run["fact_bundles"]["transit"].update(fact_source="user_supplied_structured_export")),
        ]
        for name, mutate in cases:
            alt = deepcopy(self.recorded)
            mutate(alt)
            for lane, req in (("exact", exact_request(self.pair)), ("typed", typed_request())):
                with self.subTest(lane=lane, name=name):
                    self.verify_facts_only(self.pipeline(lane, alt, req, output_draft(self.pair, self.pair)))

    def test_cited_prediction_and_one_sided_draft_fail_closed(self):
        for lane, req, exc in (("exact", exact_request(self.pair), exact.AstrologyReadingPipelineError),
                              ("typed", typed_request(), typed.AstrologyTypedReadingPipelineError)):
            with self.subTest(lane=lane):
                for draft in (output_draft(self.pair, self.pair, text="肯定會升職。"),
                              output_draft(self.pair, [self.entry])):
                    with self.assertRaisesRegex(exc, "bounded Mars tenth-house reflection and both verified crossings"):
                        self.pipeline(lane, self.recorded, req, draft)

    def test_fabricated_unsupported_marker_cannot_drop_valid_reflection(self):
        req = exact_request(self.pair)
        req["unsupported_factors"] = [{"factor": MARS_TENTH_UNSUPPORTED, "reason": "untrusted caller value"}]
        self.verify_positive(self.pipeline("exact", self.recorded, req, output_draft(self.pair, self.pair)))
        self.assertFalse(build_handoff(self.recorded, req, repo_root=ROOT)["unsupported_factors"])


if __name__ == "__main__":
    unittest.main()
