"""Controls for a multi-year index of the existing annual career route."""
from copy import deepcopy
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import astrology_annual_career_summary as annual
from tools import astrology_career_year_index as index
from tools.build_astrology_interpretation_handoff import TOOLS

ROOT = Path(__file__).resolve().parents[1]
NATAL = {
    "schema_name": "astrology_reading_request", "schema_version": "1.0.0",
    "reading_mode": "natal", "subject_ref": "AST-CAREER-YEAR-INDEX-synthetic",
    "birth": {
        "local_datetime": "1992-04-15T01:00:00", "birth_time_certainty": "exact",
        "house_system": "Placidus",
        "location": {"coordinates": {"latitude": 25.04, "longitude": 121.56,
                                     "timezone_name": "Asia/Taipei"}},
    },
}


def read(path):
    return json.loads(path.read_bytes())


class CareerYearIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.annual = {year: annual.run_summary(NATAL, year, repo_root=ROOT) for year in (2026, 2027)}

    def directory(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        return Path(scratch.name) / "index"

    def test_real_projection_matches_each_separate_annual_result(self):
        out = self.directory()
        result = index.run_index(NATAL, 2026, 2027, out, repo_root=ROOT)
        self.assertEqual(result, read(out / "index.json"))
        self.assertEqual(("complete", "Asia/Taipei"), (result["status"], result["timezone"]))
        empty, reflected = result["years"]
        self.assertEqual(("facts_only", "no_crossings", 0),
                         (empty["status"], empty["reason"], empty["crossing_count"]))
        self.assertNotIn("interpretation_handoff", empty)
        self.assertNotIn("start_taipei", empty)
        self.assertEqual(("reflected", "admitted", 2),
                         (reflected["status"], reflected["reason"], reflected["crossing_count"]))
        self.assertEqual(("2027-09-20", "2027-10-27"),
                         (reflected["start_taipei"][:10], reflected["end_taipei"][:10]))
        for row in result["years"]:
            summary, run, handoff = self.annual[row["year"]]
            self.assertEqual(summary, read(out / row["summary"]))
            self.assertEqual(run, read(out / row["calculation"]))
            if handoff is not None:
                self.assertEqual(handoff, read(out / row["interpretation_handoff"]))
        claim, = self.annual[2027][2]["selected_claims"]
        self.assertEqual(annual.CLAIM["claim_id"], claim["claim_id"])
        self.assertEqual([f["fact_id"] for f in claim["fact_refs"]], reflected["fact_ids"])
        with (out / "index.csv").open(encoding="utf-8", newline="") as handle:
            first, second = list(csv.DictReader(handle))
        self.assertEqual(("2026", "facts_only", "", "0"),
                         (first["year"], first["status"], first["start_taipei"], first["crossing_count"]))
        self.assertEqual(reflected["end_taipei"], second["end_taipei"])
        self.assertEqual(reflected["interpretation_handoff"], second["interpretation_handoff"])

    def test_real_cross_year_endpoints_are_not_joined(self):
        out = self.directory()
        first, second = index.run_index(NATAL, 2017, 2018, out, repo_root=ROOT)["years"]
        self.assertEqual((2017, "facts_only", "no_unique_pair_in_year", 1),
                         (first["year"], first["status"], first["reason"], first["crossing_count"]))
        self.assertNotIn("start_taipei", first)
        self.assertNotIn("interpretation_handoff", first)
        self.assertEqual(2018, second["year"])
        for record in (first, second):
            self.assertTrue(all(e["taipei_time"].startswith(str(record["year"]))
                                for e in read(out / record["summary"])["crossings"]))

    def test_real_retrograde_reentry_remains_facts_only(self):
        _, row = index.run_index(NATAL, 2030, 2031, self.directory(), repo_root=ROOT)["years"]
        self.assertEqual((2031, "facts_only", "no_unique_pair_in_year", 4),
                         (row["year"], row["status"], row["reason"], row["crossing_count"]))
        self.assertNotIn("fact_ids", row)
        self.assertNotIn("interpretation_handoff", row)

    def test_station_on_endpoint_stays_facts_only(self):
        summary, run, _ = self.annual[2027]
        run = deepcopy(run)
        run["fact_bundles"]["transit"]["facts"]["events"].append({
            "event_kind": "station", "moving_body": "Mars",
            "exact_time_utc": summary["crossings"][0]["exact_time_utc"],
        })
        with patch.object(annual, "run_request", return_value=run):
            retained = annual.run_summary(NATAL, 2027, repo_root=ROOT)
        with patch.object(index, "run_summary", side_effect=[self.annual[2026], retained]):
            out = self.directory()
            _, row = index.run_index(NATAL, 2026, 2027, out)["years"]
        self.assertEqual(("facts_only", "station_in_interval", 2),
                         (row["status"], row["reason"], row["crossing_count"]))
        self.assertIsNone(read(out / row["summary"])["guarded_output"])
        self.assertNotIn("interpretation_handoff", row)

    def test_first_gate_failure_stops_later_years_without_fake_zero_counts(self):
        out = self.directory()
        with patch.object(index, "run_summary", side_effect=[self.annual[2027], ValueError("fact gate")]) as run:
            result = index.run_index(NATAL, 2027, 2030, out)
        self.assertEqual([2027, 2028], [c.args[1] for c in run.call_args_list])
        self.assertEqual("blocked", result["status"])
        self.assertEqual(["reflected", "blocked", "not_run", "not_run"], [r["status"] for r in result["years"]])
        self.assertEqual(self.annual[2027][1], read(out / "2027" / "calculation.json"))
        for row in result["years"][1:]:
            self.assertNotIn("crossing_count", row)
            self.assertNotIn("calculation", row)
            self.assertFalse((out / str(row["year"])).exists())

    def test_wrong_year_does_not_relabel_a_later_reflection(self):
        out = self.directory()
        with patch.object(index, "run_summary", return_value=self.annual[2027]) as run:
            rows = index.run_index(NATAL, 2026, 2027, out)["years"]
        run.assert_called_once()
        self.assertEqual(["blocked", "not_run"], [r["status"] for r in rows])
        self.assertFalse((out / "2026").exists())

    def test_reflection_without_existing_output_admission_is_blocked(self):
        report, run, handoff = self.annual[2027]
        report = deepcopy(report)
        report["guarded_output"]["output_allowed"] = False
        with patch.object(index, "run_summary", return_value=(report, run, handoff)):
            rows = index.run_index(NATAL, 2027, 2028, self.directory())["years"]
        self.assertEqual(["blocked", "not_run"], [r["status"] for r in rows])

    def test_year_file_write_failure_has_no_published_year_or_later_run(self):
        out = self.directory()
        original = index._write

        def fail_summary(path, value):
            if path.name == "summary.json":
                raise OSError("test simulated write failure")
            return original(path, value)

        with patch.object(index, "_write", side_effect=fail_summary), \
                patch.object(index, "run_summary", return_value=self.annual[2027]) as run:
            result = index.run_index(NATAL, 2027, 2028, out)
        run.assert_called_once()
        self.assertEqual(("blocked", "annual_evidence_write_failed"),
                         (result["status"], result["years"][0]["reason"]))
        self.assertEqual("not_run", result["years"][1]["status"])
        self.assertNotIn("summary", result["years"][0])
        self.assertFalse((out / "2027").exists())
        self.assertEqual(read(out / "index.json"), result)

    def test_bad_range_or_unsupported_natal_request_does_not_start(self):
        for first, last in ((2026, 2026), (2027, 2026), (2026, 2031), (True, 2027), (9997, 9999)):
            with self.subTest(first=first, last=last), patch.object(index, "run_summary") as run:
                out = self.directory()
                with self.assertRaises(ValueError):
                    index.run_index(NATAL, first, last, out)
                run.assert_not_called()
                self.assertFalse(out.exists())
        for key, val in (("birth_time_certainty", "approximate"), ("house_system", "Whole Sign")):
            with self.subTest(key=key), patch.object(index, "run_summary") as run:
                natal = deepcopy(NATAL)
                natal["birth"][key] = val
                out = self.directory()
                with self.assertRaises(ValueError):
                    index.run_index(natal, 2026, 2027, out)
                run.assert_not_called()
                self.assertFalse(out.exists())

    def test_existing_output_remains_untouched(self):
        out = self.directory()
        out.mkdir()
        marker = out / "index.json"
        marker.write_bytes(b"keep\n")
        with patch.object(index, "run_summary") as run:
            with self.assertRaisesRegex(ValueError, "not overwrite"):
                index.run_index(NATAL, 2026, 2027, out)
        run.assert_not_called()
        self.assertEqual(b"keep\n", marker.read_bytes())

    def test_new_tool_belongs_to_interpretation_not_core(self):
        module = "tools/astrology_career_year_index.py"
        self.assertIn(module, TOOLS)
        bundle = read(ROOT / "runtime/astrology/CHATGPT_DETERMINISTIC_CORE_BUNDLE.json")
        self.assertNotIn(module, {row["path"] for row in bundle["source_files"]})
