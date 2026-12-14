"""Source-bounded Mars seventh-house reflection; all charts are synthetic."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import astrology_reading_pipeline as exact
from tools import astrology_typed_reading_pipeline as typed
from tools.astrology_evidence_selector import AstrologyEvidenceSelectionError, select_evidence
from tools.astrology_interpretation_handoff import (
    MARS_SEVENTH_CLAIM, MARS_SEVENTH_CLAIM_TYPE, MARS_SEVENTH_REGISTRY, MARS_SEVENTH_UNSUPPORTED,
)
from tools.astrology_orchestrator import run_request
from tools.astrology_output_guard import ATTESTATION_KEYS

ROOT = Path(__file__).resolve().parents[1]
CLAIM = {"registry_record_id": MARS_SEVENTH_REGISTRY, "claim_id": MARS_SEVENTH_CLAIM}
PHRASE = json.loads((ROOT / "references/astrology/mars_seventh_house_transit_claim_family_registry.json")
                    .read_text(encoding="utf-8"))["claims"][0]["normalized_statement"]
QUESTION = {"schema_version": "1.0.0", "question_id": "seventh-synthetic",
            "question": "火星何時進出本命第七宮？這段期間可以怎麼反思合作方式？"}
READING = {
    "schema_name": "astrology_reading_request", "schema_version": "1.0.0",
    "reading_mode": "transit", "subject_ref": "AST-MARS7-synthetic",
    "birth": {"local_datetime": "1992-04-15T01:00:00", "birth_time_certainty": "exact",
              "house_system": "Placidus",
              "location": {"coordinates": {"latitude": 25.04, "longitude": 121.56,
                                           "timezone_name": "Asia/Taipei"}}},
    "transit": {"start_utc": "2026-09-10T00:00:00Z", "end_utc": "2026-12-20T00:00:00Z",
                "moving_bodies": ["Mars"], "include_house_ingresses": True, "include_stations": True,
                "include_ingresses": False, "include_transit_to_natal": False},
}

def event_rows(run):
    return run["fact_bundles"]["transit"]["facts"]["events"]

def crossings(run):
    return [r for r in event_rows(run)
            if r.get("moving_body") == "Mars" and r.get("event_kind") == "house_ingress"
            and 7 in (r.get("from_house"), r.get("to_house"))]

def refs(rows):
    return [{"bundle": "transit", "fact_id": r["fact_id"]} for r in rows]

def exact_request(rows, *, claim=True):
    return {**QUESTION, "schema_name": "astrology_interpretation_request", "fact_refs": refs(rows),
            "claim_requests": [{**CLAIM, "fact_refs": refs(rows)}] if claim else []}

def typed_request(bounds=((6, 7), (7, 8)), *, claim=True):
    selectors = [
        {"selector_id": s, "selector_kind": "event", "bundle": "transit", "cardinality": "exactly_one",
         "event_kind": "house_ingress", "moving_body": "Mars", "from_house": a, "to_house": b}
        for s, (a, b) in zip(("entry", "exit"), bounds)
    ]
    return {**QUESTION, "schema_name": "astrology_typed_evidence_selection_request", "fact_selectors": selectors,
            "claim_selectors": [{"selector_id": "partnership", "registry_record_id": MARS_SEVENTH_REGISTRY,
                                 "claim_type": MARS_SEVENTH_CLAIM_TYPE, "applies_to_all": ["seventh house"],
                                 "fact_selector_ids": [s["selector_id"] for s in selectors]}] if claim else []}

def output_draft(rows, reflection=None, text=PHRASE):
    evidence = [{"text": f"火星：{r['exact_time_utc']}（UTC），第 {r['from_house']} 宮 → 第 {r['to_house']} 宮。",
                 "fact_refs": refs([r]), "claim_refs": []} for r in rows]
    if reflection is not None:
        evidence.append({"text": text, "fact_refs": refs(reflection), "claim_refs": [CLAIM]})
    return {"schema_name": "astrology_output_draft", "schema_version": "1.0.0",
            "question_id": QUESTION["question_id"],
            "conclusion": {"text": "下列是已核對的行運時間。", "fact_refs": refs(rows[:1]), "claim_refs": []},
            "evidence": evidence, "pre_send_attestations": {k: True for k in ATTESTATION_KEYS}}

class MarsSeventhCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full = run_request(READING)
        cls.pair = crossings(cls.full)
        cls.clipped_request = deepcopy(READING)
        cls.clipped_request["transit"]["end_utc"] = "2026-11-01T00:00:00Z"
        cls.clipped = run_request(cls.clipped_request)
        cls.retro_request = deepcopy(READING)
        cls.retro_request["transit"].update(start_utc="2027-01-01T00:00:00Z", end_utc="2027-06-01T00:00:00Z")
        cls.retro = run_request(cls.retro_request)

    def pipeline(self, lane, run, req, draft):
        module = exact if lane == "exact" else typed
        fn = exact.run_pipeline if lane == "exact" else typed.run_typed_pipeline
        with patch.object(module, "run_request", return_value=run):
            return fn(READING, req, draft, repo_root=ROOT)

    def check_facts_only(self, result, *, expected_rejection=True):
        self.assertEqual("ready_for_user", result["status"])
        handoff = result["stages"]["interpretation_handoff"]
        out = result["stages"]["user_facing_output"]
        self.assertEqual([], handoff["selected_claims"])
        self.assertEqual([], out["used_claim_refs"])
        self.assertEqual([], out["source_provenance"])
        self.assertNotIn(PHRASE, out["rendered_text"])
        markers = [row["factor"] for row in out["unsupported_factors"]]
        self.assertEqual(expected_rejection, MARS_SEVENTH_UNSUPPORTED in markers)

    def test_actual_complete_transit_admits_same_claim_and_two_crossings_in_both_lanes(self):
        self.assertEqual([(6, 7, "direct"), (7, 8, "direct")],
                         [(x["from_house"], x["to_house"], x["motion_direction"]) for x in self.pair])
        first = exact.run_pipeline(READING, exact_request(self.pair), output_draft(self.pair, self.pair), repo_root=ROOT)
        second = typed.run_typed_pipeline(READING, typed_request(), output_draft(self.pair, self.pair), repo_root=ROOT)
        for result in (first, second):
            self.assertEqual("ready_for_user", result["status"])
            handoff = result["stages"]["interpretation_handoff"]
            self.assertEqual(1, len(handoff["selected_claims"]))
            self.assertEqual(refs(self.pair), handoff["selected_claims"][0]["fact_refs"])
            out = result["stages"]["user_facing_output"]
            self.assertEqual([CLAIM], out["used_claim_refs"])
            self.assertEqual(2, len(out["source_provenance"][0]["sources"]))
            self.assertEqual(1, out["rendered_text"].count(PHRASE))
        self.assertEqual(first["rendered_text"], second["rendered_text"])

    def test_actual_clipped_window_returns_only_verified_entry(self):
        rows = crossings(self.clipped)
        self.assertEqual(1, len(rows))
        for lane, req in (("exact", exact_request(rows)), ("typed", typed_request())):
            result = self.pipeline(lane, self.clipped, req, output_draft(rows, self.pair))
            self.check_facts_only(result)
            if lane == "typed":
                p = result["stages"]["evidence_selection"]["selection_provenance"]
                self.assertEqual(["exit"], p["absent_mars_seventh_fact_selector_ids"])
                self.assertNotIn("absent_mars_tenth_fact_selector_ids", p)

    def test_actual_retrograde_entry_and_direct_exit_are_not_admitted(self):
        rows = crossings(self.retro)
        self.assertEqual([(8, 7, "retrograde"), (7, 8, "direct")],
                         [(x["from_house"], x["to_house"], x["motion_direction"]) for x in rows])
        for lane, req in (("exact", exact_request(rows)), ("typed", typed_request(((8, 7), (7, 8))))):
            self.check_facts_only(self.pipeline(lane, self.retro, req, output_draft(rows, rows)))

    def test_multiple_seventh_house_visits_are_facts_only_even_if_given_one_direct_pair(self):
        request = deepcopy(READING)
        request["transit"]["end_utc"] = "2027-06-01T00:00:00Z"
        run = run_request(request)
        rows = crossings(run)
        self.assertEqual(4, len(rows))
        req = typed_request()
        req["fact_selectors"][1]["cardinality"] = "one_or_more"
        for lane, trial, known in (("exact", exact_request(rows[:2]), rows[:2]),
                                   ("typed", req, [rows[0], rows[1], rows[-1]])):
            self.check_facts_only(self.pipeline(lane, run, trial, output_draft(known, rows[:2])))

    def test_timing_only_never_selects_reflection_even_with_complete_facts(self):
        for lane, req in (("exact", exact_request(self.pair, claim=False)), ("typed", typed_request(claim=False))):
            self.check_facts_only(self.pipeline(lane, self.full, req, output_draft(self.pair)), expected_rejection=False)

    def test_missing_station_search_or_interior_station_prevents_orderly_window_claim(self):
        for case in ("request disabled", "provider disabled", "interior station", "boundary station"):
            with self.subTest(case=case):
                altered = deepcopy(self.full)
                if case == "request disabled":
                    altered["normalized_request"]["transit"]["include_stations"] = False
                elif case == "provider disabled":
                    altered["fact_bundles"]["transit"]["provider"]["event_families"]["stations"] = False
                else:
                    event_rows(altered).append({"fact_id":"fact:event:station:mars:synthetic", "event_kind": "station",
                                                "moving_body": "Mars",
                                                "exact_time_utc": ("2026-10-15T00:00:00Z" if case == "interior station"
                                                                   else self.pair[0]["exact_time_utc"])})
                for lane, req in (("exact", exact_request(self.pair)), ("typed", typed_request())):
                    self.check_facts_only(self.pipeline(lane, altered, req, output_draft(self.pair, self.pair)))

    def test_changed_house_system_cusp_or_run_provenance_cannot_add_the_reflection(self):
        for mutate in (
            lambda r: r["normalized_request"]["birth"].update(house_system="Whole Sign"),
            lambda r: r["normalized_request"]["birth"].update(birth_time_certainty="approximate"),
            lambda r: crossings(r)[0].update(cusp_house_number=6),
            lambda r: crossings(r)[0].update(cusp_longitude_deg=1),
            lambda r: r["fact_bundles"]["natal"].update(subject_ref="different"),
            lambda r: r["fact_bundles"]["transit"]["provider"].update(provider_id="pyswisseph-host-transit-v1"),
        ):
            altered = deepcopy(self.full)
            mutate(altered)
            for lane, req in (("exact", exact_request(self.pair)), ("typed", typed_request())):
                self.check_facts_only(self.pipeline(lane, altered, req, output_draft(self.pair, self.pair)))

    def test_unrelated_exact_selectors_cannot_supply_a_replacement_pair(self):
        req = typed_request()
        req["fact_selectors"] += [dict(selector, selector_id=f"other-{i}")
                                  for i, selector in enumerate(req["fact_selectors"])]
        for row in req["fact_selectors"][:2]:
            row["exact_time_utc"] = "2026-10-01T00:00:00Z"
        self.check_facts_only(self.pipeline("typed", self.full, req, output_draft(self.pair, self.pair)))

    def test_missing_timing_selector_without_claim_still_fails_strictly(self):
        req = typed_request(claim=False)
        with self.assertRaisesRegex(AstrologyEvidenceSelectionError, "expected exactly one match, found 0"):
            select_evidence(self.clipped, req, repo_root=ROOT)

    def test_prediction_one_fact_and_duplicate_units_are_rejected(self):
        for lane, req, error in (("exact", exact_request(self.pair), exact.AstrologyReadingPipelineError),
                                  ("typed", typed_request(), typed.AstrologyTypedReadingPipelineError)):
            drafts = [output_draft(self.pair,self.pair, text="對方肯定會同意合作。"),
                      output_draft(self.pair,self.pair[:1]), output_draft(self.pair,self.pair)]
            drafts[-1]["evidence"].append(deepcopy(drafts[-1]["evidence"][-1]))
            for draft in drafts:
                with self.assertRaisesRegex(error, "bounded Mars seventh-house|may appear only once"):
                    self.pipeline(lane, self.full, req, draft)

    def test_caller_cannot_forge_the_reserved_rejection_marker(self):
        req = exact_request(self.pair)
        req["unsupported_factors"] = [{"factor": MARS_SEVENTH_UNSUPPORTED, "reason": "not authoritative"}]
        result = self.pipeline("exact", self.full, req, output_draft(self.pair, self.pair))
        self.assertIn(PHRASE, result["rendered_text"])
        self.assertEqual([], result["stages"]["interpretation_handoff"]["unsupported_factors"])

if __name__ == "__main__":
    unittest.main()
