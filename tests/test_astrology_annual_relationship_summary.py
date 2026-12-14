"""Annual relationship companion: true provider runs and fail-closed controls."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import astrology_annual_relationship_summary as summary

ROOT = Path(__file__).resolve().parents[1]
NATAL = {
    "schema_name": "astrology_reading_request", "schema_version": "1.0.0",
    "reading_mode": "natal", "subject_ref": "AST-ANNUAL-RELATIONSHIP-synthetic",
    "birth": {"local_datetime": "1992-04-15T01:00:00", "birth_time_certainty": "exact",
              "house_system": "Placidus",
              "location": {"coordinates": {"latitude": 25.04, "longitude": 121.56,
                                           "timezone_name": "Asia/Taipei"}}},
}

def compact(rows):
    return [(r["from_house"], r["to_house"], r["motion_direction"]) for r in rows]


class AnnualRelationshipSummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real = {year: summary.run_summary(NATAL, year, repo_root=ROOT)
                    for year in (2024, 2025, 2026, 2027, 2029)}

    def test_real_2026_admits_only_existing_claim_with_current_year_fact_ids(self):
        report, run, handoff = self.real[2026]
        self.assertEqual("reflected", report["status"])
        self.assertEqual("2025-12-31T16:00:00Z", report["search_start_utc"])
        self.assertEqual("2026-12-31T16:00:00Z", report["search_end_exclusive_utc"])
        self.assertEqual("Asia/Taipei", report["timezone"])
        self.assertTrue(report["station_search"])
        self.assertEqual([(6, 7, "direct"), (7, 8, "direct")], compact(report["crossings"]))
        self.assertEqual(["2026-09-24", "2026-12-09"], [r["taipei_time"][:10] for r in report["crossings"]])
        self.assertTrue(all(r["taipei_time"].endswith("+08:00") for r in report["crossings"]))
        original = {r["fact_id"]: r for r in run["fact_bundles"]["transit"]["facts"]["events"]}
        self.assertTrue(all(original[r["fact_id"]]["exact_time_utc"] == r["exact_time_utc"]
                            for r in report["crossings"]))
        self.assertEqual(1, len(handoff["selected_claims"]))
        out = report["guarded_output"]
        self.assertEqual("ready_for_user", out["status"])
        self.assertTrue(out["output_allowed"])
        self.assertEqual([], out["conclusion"]["claim_refs"])
        self.assertEqual([summary.CLAIM], out["used_claim_refs"])
        self.assertEqual([{"bundle": "transit", "fact_id": r["fact_id"]} for r in report["crossings"]],
                         out["used_fact_refs"])
        self.assertEqual(2, len(out["source_provenance"][0]["sources"]))
        self.assertEqual(1, out["rendered_text"].count(handoff["selected_claims"][0]["normalized_statement"]))
        self.assertIn("不推測對方", out["rendered_text"])

    def assert_facts_only(self, report, reason):
        self.assertEqual("facts_only", report["status"])
        self.assertEqual(reason, report["reflection_status"])
        self.assertIsNone(report["guarded_output"])

    def test_real_cross_year_entry_only_is_not_paired_with_next_year(self):
        report, _, handoff = self.real[2024]
        self.assertEqual([(6, 7, "direct")], compact(report["crossings"]))
        self.assert_facts_only(report, "no_unique_pair_in_year")
        self.assertIsNone(handoff)

    def test_real_multiple_yearly_crossings_do_not_cherry_pick_complete_pair(self):
        report, _, handoff = self.real[2025]
        self.assertEqual([(7, 6, "retrograde"), (6, 7, "direct"), (7, 8, "direct")],
                         compact(report["crossings"]))
        self.assert_facts_only(report, "no_unique_pair_in_year")
        self.assertIsNone(handoff)

    def test_real_retrograde_entry_offers_only_verified_crossings(self):
        report, _, handoff = self.real[2027]
        self.assertEqual([(8, 7, "retrograde"), (7, 8, "direct")], compact(report["crossings"]))
        self.assert_facts_only(report, "canonical_window_not_admitted")
        self.assertEqual([], handoff["selected_claims"])
        self.assertIn(summary.MARS_SEVENTH_UNSUPPORTED, [r["factor"] for r in handoff["unsupported_factors"]])

    def test_real_no_crossings_is_not_an_error_or_a_claim(self):
        report, _, handoff = self.real[2029]
        self.assertEqual([], report["crossings"])
        self.assert_facts_only(report, "no_crossings")
        self.assertIsNone(handoff)

    def test_next_year_midnight_is_excluded_even_if_provider_returns_it(self):
        run = deepcopy(self.real[2026][1])
        config = run["normalized_request"]["transit"]
        next(r for r in run["fact_bundles"]["transit"]["facts"]["events"]
             if r["event_kind"] == "house_ingress" and r["from_house"] == 7)["exact_time_utc"] = config["end_utc"]
        with patch.object(summary, "run_request", return_value=run):
            report, _, handoff = summary.run_summary(NATAL, 2026, repo_root=ROOT)
        self.assertEqual([(6, 7, "direct")], compact(report["crossings"]))
        self.assert_facts_only(report, "no_unique_pair_in_year")
        self.assertIsNone(handoff)

    def test_station_between_pair_uses_canonical_refusal_not_replacement_prose(self):
        run = deepcopy(self.real[2026][1])
        run["fact_bundles"]["transit"]["facts"]["events"].append({
            "fact_id": "fact:event:station:mars:annual-synthetic-injected", "event_kind": "station",
            "moving_body": "Mars", "exact_time_utc": "2026-10-15T00:00:00Z",
        })
        with patch.object(summary, "run_request", return_value=run):
            report, _, _ = summary.run_summary(NATAL, 2026, repo_root=ROOT)
        self.assert_facts_only(report, "canonical_window_not_admitted")

    def test_missing_verified_provider_station_or_year_is_not_a_facts_only_success(self):
        for key, replacement in (("provider_id", "pyswisseph-host-transit-v1"),
                                 ("search_end_utc", "2026-12-09T00:00:00Z"),
                                 ("event_families", {"stations": False, "house_ingresses": True})):
            with self.subTest(key=key):
                run = deepcopy(self.real[2026][1])
                run["fact_bundles"]["transit"]["provider"][key] = replacement
                with patch.object(summary, "run_request", return_value=run), self.assertRaises(ValueError):
                    summary.run_summary(NATAL, 2026, repo_root=ROOT)

    def test_output_guard_refusal_is_not_facts_only_success(self):
        with patch.object(summary, "run_request", return_value=self.real[2026][1]), patch.object(
            summary, "build_output", return_value={"status": "rejected", "output_allowed": False}
        ), self.assertRaisesRegex(ValueError, "output was not admitted"):
            summary.run_summary(NATAL, 2026, repo_root=ROOT)

    def test_unsupported_inputs_stop_before_calculation(self):
        for changes in ({"birth_time_certainty": "approximate"}, {"birth_time_certainty": "unknown"},
                        {"house_system": "Whole Sign"}):
            wrong = deepcopy(NATAL)
            wrong["birth"].update(changes)
            with self.subTest(**changes), patch.object(summary, "run_request") as called, self.assertRaises(ValueError):
                try:
                    summary.run_summary(wrong, 2026, repo_root=ROOT)
                finally:
                    called.assert_not_called()
        with self.assertRaisesRegex(ValueError, "year"):
            summary.build_request(NATAL, True)

    def test_cli_original_calculation_and_non_overwrite(self):
        with TemporaryDirectory() as root:
            seed = Path(root) / "synthetic.json"
            target = Path(root) / "annual"
            seed.write_text(json.dumps(NATAL), encoding="utf-8")
            cmd = [sys.executable, "-B", "-m", "tools.astrology_annual_relationship_summary",
                   str(seed), "--year", "2026", "--output-dir", str(target)]
            result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual("reflected", json.loads(result.stdout)["status"])
            self.assertEqual({"summary.json", "calculation.json", "interpretation_handoff.json"},
                             {p.name for p in target.iterdir()})
            self.assertEqual(self.real[2026][1],
                             json.loads((target / "calculation.json").read_text(encoding="utf-8")))
            before = {p.name: p.read_bytes() for p in target.iterdir()}
            refused = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual(1, refused.returncode)
            self.assertIn("will not overwrite", refused.stderr)
            self.assertEqual(before, {p.name: p.read_bytes() for p in target.iterdir()})


if __name__ == "__main__":
    unittest.main()
