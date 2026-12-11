"""The Astrology interpretation entry points only need a resolver for place input."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools.astrology_orchestrator import run_request


ROOT = Path(__file__).resolve().parents[1]
PIPELINES = (
    ("tools.astrology_reading_pipeline", "astrology_reading_pipeline_run"),
    ("tools.astrology_typed_reading_pipeline", "astrology_typed_reading_pipeline_run"),
)
TRANSIT_REGISTRY = "transit-interpretation-research-v1"
TRANSIT_POLICY = "claim:project-transit-facts-before-interpretation"

# Keep the required ephemeris available. The finder guards against accidentally
# importing the optional resolver or geonamescache even when installed in CI.
CLI = """
import importlib.abc
import runpy
import sys
import types

root, module, resolver_mode, *args = sys.argv[1:]
sys.path.insert(0, root)

class OfflinePlaceFixture(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "tools.astrology_place_resolver" and resolver_mode == "absent":
            raise ModuleNotFoundError("place resolver not materialized", name=fullname)
        if fullname == "geonamescache":
            raise ModuleNotFoundError("optional geonamescache is absent", name=fullname)
        return None

sys.meta_path.insert(0, OfflinePlaceFixture())
if resolver_mode == "empty_dataset":
    dependency = types.ModuleType("geonamescache")
    dependency.__version__ = "test-fixture"
    class EmptyGeoNamesCache:
        def __init__(self, **kwargs):
            pass
        def search_cities(self, query, **kwargs):
            return []
    dependency.GeonamesCache = EmptyGeoNamesCache
    sys.modules["geonamescache"] = dependency
sys.argv = [module, *args]
runpy.run_module(module, run_name="__main__")
"""


class AstrologyPipelineOptionalPlaceResolverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = ROOT / "tests/fixtures/astrology_reading_request_transit_v1.json"
        cls.reading = json.loads(fixture.read_text(encoding="utf-8"))
        cls.reading["birth"]["location"] = {
            "coordinates": {"latitude": 35.6895, "longitude": 139.6917, "timezone_name": "Asia/Tokyo"}
        }
        cls.reading["transit"].update(
            start_utc="2026-06-14T00:00:00Z", end_utc="2026-06-17T00:00:00Z"
        )
        witness = run_request(cls.reading)
        cls.event, = witness["fact_bundles"]["transit"]["facts"]["events"]
        event = cls.event
        fact = {"bundle": "transit", "fact_id": event["fact_id"]}
        claim = {"registry_record_id": TRANSIT_REGISTRY, "claim_id": TRANSIT_POLICY}
        cls.exact = {
            "schema_name": "astrology_interpretation_request", "schema_version": "1.0.0",
            "question_id": "fixture-optional-place-resolver", "question": "When is the exact contact?",
            "fact_refs": [fact], "claim_requests": [{**claim, "fact_refs": [fact]}],
        }
        cls.typed = {
            "schema_name": "astrology_typed_evidence_selection_request", "schema_version": "1.0.0",
            "question_id": cls.exact["question_id"], "question": cls.exact["question"],
            "fact_selectors": [{
                "selector_id": "exact-contact", "selector_kind": "event", "bundle": "transit",
                "cardinality": "exactly_one", "event_kind": "transit_to_natal",
                "moving_body": "Sun", "natal_target": "Sun", "aspect": "conjunction",
            }],
            "claim_selectors": [{
                "selector_id": "timing-policy", "registry_record_id": TRANSIT_REGISTRY,
                "claim_type": "transit_policy", "applies_to_all": ["transit", "exact passage"],
                "fact_selector_ids": ["exact-contact"],
            }],
        }
        cls.draft = {
            "schema_name": "astrology_output_draft", "schema_version": "1.0.0",
            "question_id": cls.exact["question_id"],
            "conclusion": {
                "text": f"The synthetic exact contact is {event['exact_time_utc']}.",
                "fact_refs": [fact], "claim_refs": [claim],
            },
            "evidence": [{
                "text": "The contact time is produced by the deterministic provider.",
                "fact_refs": [fact], "claim_refs": [claim],
            }],
            "pre_send_attestations": {
                "direct_answer_checked": True, "scope_and_exclusions_checked": True,
                "evidence_language_checked": True, "conclusion_consistency_checked": True,
                "unresolved_handling_checked": True, "eligible_layer_checked": True,
                "structured_fact_provenance_checked": True, "unsupported_factor_boundary_checked": True,
                "conflict_and_caution_checked": True,
            },
        }

    def run_cli(self, index, reading, resolver_mode):
        with tempfile.TemporaryDirectory() as directory:
            input_paths = []
            for name, value in (
                ("request", reading), ("interpretation", (self.exact, self.typed)[index]), ("draft", self.draft)
            ):
                path = Path(directory) / f"{name}.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                input_paths.append(str(path))
            completed = subprocess.run(
                [sys.executable, "-I", "-B", "-c", CLI, str(ROOT), PIPELINES[index][0],
                 resolver_mode, *input_paths],
                capture_output=True, text=True, timeout=30, check=False,
            )
        self.assertEqual("", completed.stderr, completed.stderr)
        return completed.returncode, json.loads(completed.stdout)

    def named_place_request(self):
        req = json.loads(json.dumps(self.reading))
        req["birth"]["location"] = {"place": {"name": "Tokyo", "country_code": "jp"}}
        return req

    def test_coordinate_transit_reaches_user_output_without_resolver(self):
        for index, (module, schema) in enumerate(PIPELINES):
            with self.subTest(module=module):
                code, result = self.run_cli(index, self.reading, "absent")
                self.assertEqual(0, code)
                self.assertEqual(schema, result["schema_name"])
                self.assertEqual("ready_for_user", result["status"])
                self.assertTrue(result["output_allowed"])
                run = result["stages"]["reading_run"]
                self.assertEqual("explicit_coordinates", run["input_resolution"]["resolution_mode"])
                self.assertEqual([self.event], run["fact_bundles"]["transit"]["facts"]["events"])
                self.assertIn(self.event["exact_time_utc"], result["rendered_text"])

    def test_named_place_missing_dependency_is_a_structured_rejection(self):
        for index, (module, schema) in enumerate(PIPELINES):
            with self.subTest(module=module):
                code, result = self.run_cli(index, self.named_place_request(), "dependency_absent")
                self.assertEqual(1, code)
                self.assertEqual(schema, result["schema_name"])
                self.assertEqual("rejected", result["status"])
                self.assertFalse(result["output_allowed"])
                self.assertIn("place resolver runtime unavailable", result["error"])
                self.assertIn("coordinates + IANA timezone", result["error"])

    def test_real_resolver_error_class_still_maps_to_structured_rejection(self):
        for index, (module, schema) in enumerate(PIPELINES):
            with self.subTest(module=module):
                code, result = self.run_cli(index, self.named_place_request(), "empty_dataset")
                self.assertEqual(1, code)
                self.assertEqual(schema, result["schema_name"])
                self.assertEqual("rejected", result["status"])
                self.assertFalse(result["output_allowed"])
                self.assertEqual("place not found in offline GeoNames city dataset", result["error"])
