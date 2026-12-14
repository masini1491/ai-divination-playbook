"""Test the annual career companion with synthetic charts and bounded controls."""
from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import astrology_annual_career_summary as summary
from tools import build_astrology_interpretation_handoff as packaging

ROOT = Path(__file__).resolve().parents[1]
NATAL = {
    "schema_name": "astrology_reading_request", "schema_version": "1.0.0",
    "reading_mode": "natal", "subject_ref": "AST-ANNUAL-CAREER-synthetic",
    "birth": {"local_datetime": "1992-04-15T01:00:00", "birth_time_certainty": "exact",
              "house_system": "Placidus",
              "location": {"coordinates": {"latitude": 25.04, "longitude": 121.56,
                                           "timezone_name": "Asia/Taipei"}}},
}


def crossings(report):
    return [(r["from_house"], r["to_house"], r["motion_direction"]) for r in report["crossings"]]


def event_rows(run):
    return run["fact_bundles"]["transit"]["facts"]["events"]


class AnnualCareerSummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real = {year: summary.run_summary(NATAL, year, repo_root=ROOT)
                    for year in (2017, 2026, 2027, 2031)}

    def assert_facts_only(self, result, reason):
        report, _, _ = result
        self.assertEqual("facts_only", report["status"])
        self.assertEqual(reason, report["reflection_status"])
        self.assertIsNone(report["guarded_output"])

    def test_real_full_year_binds_one_existing_reflection_to_both_original_facts(self):
        report, run, handoff = self.real[2027]
        self.assertEqual(("reflected", "admitted"), (report["status"], report["reflection_status"]))
        self.assertEqual("Asia/Taipei", report["timezone"])
        self.assertEqual("2026-12-31T16:00:00Z", report["search_start_utc"])
        self.assertEqual("2027-12-31T16:00:00Z", report["search_end_exclusive_utc"])
        self.assertEqual([(9, 10, "direct"), (10, 11, "direct")], crossings(report))
        self.assertEqual(["2027-09-20", "2027-10-27"],
                         [r["taipei_time"][:10] for r in report["crossings"]])
        self.assertEqual(summary.TRANSIT_PROVIDER, report["provider"])
        self.assertTrue(run["fact_bundles"]["transit"]["provider"]["event_families"]["stations"])
        original = {r["fact_id"]: r for r in event_rows(run)}
        refs = []
        for row in report["crossings"]:
            when = summary._from_utc(row["exact_time_utc"])
            self.assertEqual(when.astimezone(summary.TAIPEI).isoformat(), row["taipei_time"])
            self.assertEqual(original[row["fact_id"]]["exact_time_utc"], row["exact_time_utc"])
            refs.append({"bundle": "transit", "fact_id": row["fact_id"]})
        claim, = handoff["selected_claims"]
        self.assertEqual(refs, claim["fact_refs"])
        out = report["guarded_output"]
        self.assertEqual("ready_for_user", out["status"])
        self.assertEqual([], out["conclusion"]["claim_refs"])
        self.assertEqual([summary.CLAIM], out["used_claim_refs"])
        self.assertCountEqual(refs, out["used_fact_refs"])
        self.assertEqual(2, len(out["source_provenance"][0]["sources"]))
        self.assertEqual(1, out["rendered_text"].count(claim["normalized_statement"]))

    def test_real_clipped_cross_year_does_not_pair_beyond_year(self):
        result = self.real[2017]
        self.assert_facts_only(result, "no_unique_pair_in_year")
        self.assertEqual([(9, 10, "direct")], crossings(result[0]))
        self.assertIsNone(result[2])

    def test_real_retrograde_reentry_does_not_cherry_pick_later_pair(self):
        result = self.real[2031]
        self.assert_facts_only(result, "no_unique_pair_in_year")
        self.assertEqual([(9, 10, "direct"), (10, 9, "retrograde"),
                          (9, 10, "direct"), (10, 11, "direct")], crossings(result[0]))
        self.assertIsNone(result[2])

    def test_real_empty_verified_search_has_no_claim_but_is_not_an_error(self):
        result = self.real[2026]
        self.assert_facts_only(result, "no_crossings")
        self.assertEqual([], result[0]["crossings"])
        self.assertIsNone(result[2])

    def test_next_year_midnight_is_excluded(self):
        run = deepcopy(self.real[2027][1])
        row = next(r for r in event_rows(run)
                   if r["event_kind"] == "house_ingress" and r["from_house"] == 10)
        row["exact_time_utc"] = run["normalized_request"]["transit"]["end_utc"]
        with patch.object(summary, "run_request", return_value=run):
            result = summary.run_summary(NATAL, 2027, repo_root=ROOT)
        self.assert_facts_only(result, "no_unique_pair_in_year")
        self.assertEqual([(9, 10, "direct")], crossings(result[0]))

    def test_station_inside_or_on_boundary_refuses_even_with_direct_crossings(self):
        report, verified, _ = self.real[2027]
        entry, leave = [summary._from_utc(row["exact_time_utc"]) for row in report["crossings"]]
        for when in (entry, entry + (leave - entry) / 2, leave):
            with self.subTest(when=when):
                run = deepcopy(verified)
                event_rows(run).append({"event_kind": "station", "moving_body": "Mars",
                                        "exact_time_utc": summary._iso_utc(when)})
                with patch.object(summary, "run_request", return_value=run), patch.object(summary, "build_handoff") as build:
                    result = summary.run_summary(NATAL, 2027, repo_root=ROOT)
                    build.assert_not_called()
                self.assert_facts_only(result, "station_in_interval")
                self.assertEqual(report["crossings"], result[0]["crossings"])
                self.assertIsNone(result[2])

    def test_station_outside_pair_does_not_refuse(self):
        report, verified, _ = self.real[2027]
        entry = summary._from_utc(report["crossings"][0]["exact_time_utc"])
        run = deepcopy(verified)
        event_rows(run).append({"event_kind": "station", "moving_body": "Mars",
                                "exact_time_utc": summary._iso_utc(entry - timedelta(seconds=1))})
        with patch.object(summary, "run_request", return_value=run):
            self.assertEqual("reflected", summary.run_summary(NATAL, 2027, repo_root=ROOT)[0]["status"])

    def test_canonical_window_refusal_is_facts_only_for_wrong_direction(self):
        report, original, _ = self.real[2027]
        run = deepcopy(original)
        ref = report["crossings"][0]["fact_id"]
        next(row for row in event_rows(run) if row["fact_id"] == ref)["motion_direction"] = "retrograde"
        with patch.object(summary, "run_request", return_value=run):
            result = summary.run_summary(NATAL, 2027, repo_root=ROOT)
        self.assert_facts_only(result, "canonical_window_not_admitted")
        self.assertEqual([], result[2]["selected_claims"])

    def test_unverified_execution_or_coverage_stops_instead_of_empty_success(self):
        verified = self.real[2027][1]
        scenarios = (
            (("runtime_gates", "transit", "status"), "rejected", "Fact Gates"),
            (("fact_bundles", "transit", "provider", "provider_id"), "other", "paired portable"),
            (("fact_bundles", "transit", "provider", "search_end_utc"), "2027-08-01T00:00:00Z", "civil year"),
            (("fact_bundles", "transit", "provider", "event_families", "stations"), False, "station search"),
            (("normalized_request", "transit", "include_stations"), False, "station search"),
        )
        for path, value, diagnostic in scenarios:
            with self.subTest(path=path):
                run = deepcopy(verified)
                parent = run
                for part in path[:-1]:
                    parent = parent[part]
                parent[path[-1]] = value
                with patch.object(summary, "run_request", return_value=run), self.assertRaisesRegex(ValueError, diagnostic):
                    summary.run_summary(NATAL, 2027, repo_root=ROOT)

    def test_output_guard_failure_is_not_facts_only_success(self):
        with patch.object(summary, "run_request", return_value=self.real[2027][1]), patch.object(
            summary, "build_output", return_value={"status": "rejected", "output_allowed": False}
        ), self.assertRaisesRegex(ValueError, "output was not admitted"):
            summary.run_summary(NATAL, 2027, repo_root=ROOT)

    def test_unsupported_input_does_not_start_calculation(self):
        for changes in ({"birth_time_certainty": "approximate"}, {"birth_time_certainty": "unknown"},
                        {"house_system": "Whole Sign"}):
            wrong = deepcopy(NATAL)
            wrong["birth"].update(changes)
            with self.subTest(**changes), patch.object(summary, "run_request") as called:
                with self.assertRaises(ValueError):
                    summary.run_summary(wrong, 2027, repo_root=ROOT)
                called.assert_not_called()
        with self.assertRaisesRegex(ValueError, "year"):
            summary.build_request(NATAL, True)

    def test_cli_retains_original_run_and_refuses_to_overwrite(self):
        with TemporaryDirectory() as root:
            seed, dest = Path(root) / "synthetic.json", Path(root) / "annual"
            seed.write_text(json.dumps(NATAL), encoding="utf-8")
            cmd = [sys.executable, "-B", "-m", "tools.astrology_annual_career_summary",
                   str(seed), "--year", "2027", "--output-dir", str(dest)]
            first = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual(0, first.returncode, first.stderr)
            self.assertEqual("reflected", json.loads(first.stdout)["status"])
            self.assertEqual(self.real[2027][1], json.loads((dest / "calculation.json").read_text()))
            before = {p.name: p.read_bytes() for p in dest.iterdir()}
            self.assertEqual({"summary.json", "calculation.json", "interpretation_handoff.json"}, set(before))
            retry = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual(1, retry.returncode)
            self.assertIn("will not overwrite", retry.stderr)
            self.assertEqual(before, {p.name: p.read_bytes() for p in dest.iterdir()})

    def test_explicit_companion_packaging_contains_new_entrypoint(self):
        self.assertIn("tools/astrology_annual_career_summary.py", packaging.TOOLS)


if __name__ == "__main__":
    unittest.main()
