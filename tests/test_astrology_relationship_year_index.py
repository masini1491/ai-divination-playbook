"""The multi-year index must not create an interpretation path of its own."""
from copy import deepcopy
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import astrology_annual_relationship_summary as annual
from tools import astrology_relationship_year_index as index
from tools.build_astrology_interpretation_handoff import TOOLS

ROOT = Path(__file__).resolve().parents[1]
NATAL = {
    "schema_name": "astrology_reading_request", "schema_version": "1.0.0",
    "reading_mode": "natal", "subject_ref": "AST-RELATIONSHIP-INDEX-synthetic",
    "birth": {"local_datetime": "1992-04-15T01:00:00", "birth_time_certainty": "exact",
              "house_system": "Placidus",
              "location": {"coordinates": {"latitude": 25.04, "longitude": 121.56,
                                           "timezone_name": "Asia/Taipei"}}},
}


class RelationshipYearIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real = {y: annual.run_summary(NATAL, y, repo_root=ROOT) for y in (2024, 2026, 2027, 2029)}

    def make_dir(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name) / "index"

    def read(self, path):
        return json.loads(path.read_bytes())

    def test_real_reflection_and_retrograde_refusal_keep_original_year_evidence(self):
        target = self.make_dir()
        result = index.run_index(NATAL, 2026, 2027, target, repo_root=ROOT)
        self.assertEqual(result, self.read(target / "index.json"))
        self.assertEqual("complete", result["status"])
        reflected, rejected = result["years"]
        self.assertEqual(["reflected", "facts_only"], [v["status"] for v in result["years"]])
        self.assertEqual("canonical_window_not_admitted", rejected["reason"])
        self.assertEqual(2, rejected["crossing_count"])
        self.assertNotIn("start_taipei", rejected)
        self.assertNotIn("fact_ids", rejected)
        for row in result["years"]:
            report, calculation, handoff = self.real[row["year"]]
            for key, expected in (("summary", report), ("calculation", calculation),
                                  ("interpretation_handoff", handoff)):
                self.assertEqual(expected, self.read(target / row[key]))
        claim, = self.real[2026][2]["selected_claims"]
        self.assertEqual([ref["fact_id"] for ref in claim["fact_refs"]], reflected["fact_ids"])
        self.assertTrue(reflected["start_taipei"].startswith("2026-09-24T"))
        self.assertTrue(reflected["end_taipei"].startswith("2026-12-09T"))
        with (target / "index.csv").open(encoding="utf-8", newline="") as stream:
            one, two = list(csv.DictReader(stream))
        self.assertEqual((one["start_taipei"], one["end_taipei"]),
                         (reflected["start_taipei"], reflected["end_taipei"]))
        self.assertEqual((two["start_taipei"], two["end_taipei"]), ("", ""))

    def test_real_cross_year_is_not_stitched_even_when_next_year_is_in_scope(self):
        result = index.run_index(NATAL, 2024, 2025, self.make_dir(), repo_root=ROOT)
        truncated, next_year = result["years"]
        self.assertEqual((2024, "facts_only", "no_unique_pair_in_year", 1),
                         (truncated["year"], truncated["status"], truncated["reason"], truncated["crossing_count"]))
        self.assertNotIn("start_taipei", truncated)
        self.assertNotIn("interpretation_handoff", truncated)
        self.assertEqual(2025, next_year["year"])
        if next_year["status"] == "reflected":
            self.assertTrue(next_year["start_taipei"].startswith("2025-"))
            self.assertTrue(next_year["end_taipei"].startswith("2025-"))

    def test_real_no_crossings_is_zero_and_not_a_failed_year(self):
        target = self.make_dir()
        result = index.run_index(NATAL, 2028, 2029, target, repo_root=ROOT)
        row = result["years"][1]
        self.assertEqual(("facts_only", "no_crossings", 0),
                         (row["status"], row["reason"], row["crossing_count"]))
        self.assertEqual(self.real[2029][1], self.read(target / row["calculation"]))

    def test_execution_failure_does_not_become_no_crossings_or_continue(self):
        target = self.make_dir()
        with patch.object(index, "run_summary", side_effect=[self.real[2026], ValueError("Fact Gate")]) as run:
            result = index.run_index(NATAL, 2026, 2029, target)
        self.assertEqual([2026, 2027], [call.args[1] for call in run.call_args_list])
        self.assertEqual("blocked", result["status"])
        self.assertEqual(["reflected", "blocked", "not_run", "not_run"], [r["status"] for r in result["years"]])
        self.assertTrue((target / "2026" / "calculation.json").is_file())
        for row in result["years"][1:]:
            self.assertNotIn("calculation", row)
            self.assertNotIn("crossing_count", row)
            self.assertFalse((target / str(row["year"])).exists())

    def test_wrong_year_from_upstream_cannot_be_relabelled(self):
        target = self.make_dir()
        with patch.object(index, "run_summary", return_value=self.real[2027]) as run:
            result = index.run_index(NATAL, 2026, 2027, target)
        run.assert_called_once()
        self.assertEqual(["blocked", "not_run"], [row["status"] for row in result["years"]])
        self.assertFalse((target / "2026").exists())

    def test_invalid_range_and_unsupported_seed_do_not_start_a_year(self):
        for start, end in ((2026, 2026), (2026, 2031), (2027, 2026), (True, 2027), (9997, 9999)):
            with self.subTest(start=start, end=end), patch.object(index, "run_summary") as run:
                target = self.make_dir()
                with self.assertRaises(ValueError):
                    index.run_index(NATAL, start, end, target)
                self.assertFalse(target.exists())
                run.assert_not_called()
        for key, setting in (("birth_time_certainty", "approximate"), ("house_system", "Whole Sign")):
            seed = deepcopy(NATAL)
            seed["birth"][key] = setting
            with self.subTest(key=key), patch.object(index, "run_summary") as run:
                target = self.make_dir()
                with self.assertRaises(ValueError):
                    index.run_index(seed, 2026, 2027, target)
                self.assertFalse(target.exists())
                run.assert_not_called()

    def test_existing_output_not_overwritten_or_reused(self):
        target = self.make_dir()
        target.mkdir()
        sentinel = target / "index.json"
        sentinel.write_bytes(b"keep\n")
        with patch.object(index, "run_summary") as run:
            with self.assertRaisesRegex(ValueError, "not overwrite"):
                index.run_index(NATAL, 2026, 2027, target)
        self.assertEqual(b"keep\n", sentinel.read_bytes())
        run.assert_not_called()

    def test_companion_owns_new_module_and_core_is_unchanged(self):
        self.assertIn("tools/astrology_relationship_year_index.py", TOOLS)
        bundle = ROOT / "runtime/astrology/CHATGPT_DETERMINISTIC_CORE_BUNDLE.json"
        self.assertNotIn("tools/astrology_relationship_year_index.py",
                         {row["path"] for row in self.read(bundle)["source_files"]})


if __name__ == "__main__":
    unittest.main()
