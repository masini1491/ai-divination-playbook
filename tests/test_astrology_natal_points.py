"""Position-only optional natal points, tested with synthetic inputs."""
import copy
import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from tools.astrology_natal_chart import ChartRefusal, render_chart
from tools.astrology_natal_points import NatalPointError, vertex_longitude
from tools.astrology_orchestrator import OrchestrationInputError, normalize_request, run_request
from tools.astrology_runtime import validate_bundle

ROOT = Path(__file__).resolve().parents[1]
SVG = "{http://www.w3.org/2000/svg}"


def request(points=()):
    data = {
        "schema_name": "astrology_reading_request",
        "schema_version": "1.0.0",
        "reading_mode": "natal",
        "subject_ref": "synthetic-natal-point-acceptance",
        "birth": {
            "birth_time_certainty": "exact",
            "local_datetime": "1992-04-15T10:24:00",
            "location": {"coordinates": {
                "latitude": 25.04, "longitude": 121.56, "timezone_name": "Asia/Taipei",
            }},
        },
    }
    if points:
        data["natal_points"] = list(points)
    return data


def natal(run):
    return run["fact_bundles"]["natal"]


class NatalPointsTests(unittest.TestCase):
    def test_vertex_reference_and_singular_geometry(self):
        evidence = json.loads((ROOT / "references/astrology/astrology_exp4_special_points_geometry.json").read_text())
        fixture = evidence["representative_results"]["greenwich"]
        actual = vertex_longitude(fixture["project_armc_deg"], fixture["project_obliquity_deg"], 51.4779)
        self.assertAlmostEqual(actual, fixture["project_vertex_deg"], places=10)
        self.assertLess(abs(actual - fixture["swiss_vertex_deg"]), 0.05)
        for armc, eps, latitude in [(0, 23, 90), (0, 0, 0), (float("nan"), 23, 30)]:
            with self.subTest(armc=armc, eps=eps, latitude=latitude), self.assertRaises(NatalPointError):
                vertex_longitude(armc, eps, latitude)

    def test_explicit_vertex_adds_only_a_position_and_draws_it(self):
        base = natal(run_request(request()))
        run = run_request(request(["Vertex"]))
        bundle = natal(run)
        points = bundle["facts"]["objects"][len(base["facts"]["objects"]):]
        self.assertEqual([row["object_id"] for row in points], ["Vertex"])
        self.assertEqual(bundle["facts"]["objects"][:-1], base["facts"]["objects"])
        self.assertEqual(bundle["facts"]["houses"], base["facts"]["houses"])
        self.assertEqual(bundle["facts"]["aspects"], base["facts"]["aspects"])
        self.assertIn(points[0]["house_number"], range(1, 13))
        self.assertEqual(run["runtime_gates"]["natal"]["status"], "admitted")
        overview, details = render_chart(run, intent="chart")
        anchors = [g.get("data-object") for g in ET.fromstring(overview).iter(SVG + "g")]
        self.assertIn("Vertex", anchors)
        self.assertIn("宿命點", details.decode())
        self.assertNotIn("宿命點", render_chart(run_request(request()), intent="chart")[1].decode())

    def test_transit_unknown_time_and_unsupported_ids_are_rejected(self):
        unknown = request(["Vertex"])
        unknown["birth"].pop("local_datetime")
        unknown["birth"].update(birth_time_certainty="unknown", local_date="1992-04-15")
        transit = json.loads((ROOT / "tests/fixtures/astrology_reading_request_transit_v1.json").read_text())
        transit["natal_points"] = ["Vertex"]
        invalid = [unknown, transit, request(["Vertex", "Vertex"]), request(["EastPoint"]), request(["Lilith"])]
        for candidate in invalid:
            with self.subTest(candidate=candidate.get("natal_points")), self.assertRaises(OrchestrationInputError):
                normalize_request(candidate)

    def test_modified_point_evidence_and_changed_request_do_not_render(self):
        run = run_request(request(["Vertex"]))
        for field, value, code in [
            ("house_number", 0, "NATAL_POINT_PLACEMENT"),
            ("sign_degree", 0, "NATAL_POINT_PLACEMENT"),
            ("derivation_policy", "guessed", "NATAL_POINT_PLACEMENT"),
        ]:
            bad = copy.deepcopy(natal(run))
            bad["facts"]["objects"][-1][field] = value
            self.assertIn(code, {error["code"] for error in validate_bundle(bad)})
        bad = copy.deepcopy(natal(run))
        del bad["provider"]["natal_points"]
        self.assertIn("NATAL_POINT_PROVENANCE", {error["code"] for error in validate_bundle(bad)})
        del run["normalized_request"]["natal_points"]
        with self.assertRaisesRegex(ChartRefusal, "NATAL_POINT_REQUEST_MISMATCH"):
            render_chart(run, intent="chart")

    def test_mean_black_moon_matches_same_definition_reference(self):
        from tools.astrology_natal_points import mean_black_moon_lilith_longitude
        data = json.loads((ROOT / "references/astrology/astrology_exp2_mean_lilith_iers2003_parity.json").read_text())
        fixture = data["notable_rows"]["erfa_worst"]
        actual = mean_black_moon_lilith_longitude(fixture["t_centuries"])
        self.assertLess(abs(actual - fixture["erfa_deg"])*3600, 0.0001)
        self.assertAlmostEqual(mean_black_moon_lilith_longitude(2), data["notable_rows"]["xalen_worst"]["candidate_deg"], places=9)
        self.assertTrue(0 <= mean_black_moon_lilith_longitude(-2) < 360)
        for invalid in (2.0001, -2.0001, float("inf"), True):
            with self.assertRaises(NatalPointError):
                mean_black_moon_lilith_longitude(invalid)

    def test_both_points_approximate_whole_sign_and_explicit_admission(self):
        from tools.astrology_natal_points import POLICIES
        candidate = request(["MeanBlackMoonLilith", "Vertex"])
        candidate["birth"].update(birth_time_certainty="approximate", house_system="Whole Sign")
        run = run_request(candidate)
        bundle = natal(run)
        extra = bundle["facts"]["objects"][-2:]
        self.assertEqual([row["object_id"] for row in extra], candidate["natal_points"])
        self.assertEqual({row["object_id"]: row["derivation_policy"] for row in extra}, POLICIES)
        self.assertTrue(all(row["house_number"] in range(1, 13) for row in extra))
        self.assertTrue(all("motion" not in row and "speed_deg_per_day" not in row for row in extra))
        for fact in extra:
            self.assertFalse(any(fact["fact_id"] in (a["left_ref"], a["right_ref"]) for a in bundle["facts"]["aspects"]))
        manifest = json.loads((ROOT / "admissions/astrology/ASTROLOGY_PRODUCTION_ADMISSION_V1.json").read_text())
        self.assertEqual(manifest["natal_point_positions"]["policies"], POLICIES)
        self.assertFalse(manifest["natal_point_positions"]["semantic_interpretation_authority"])
        self.assertFalse(manifest["natal_point_positions"]["default_aspect_participation"])
        overview, details = render_chart(run, intent="draw")
        anchors = {g.get("data-object") for g in ET.fromstring(overview).iter(SVG + "g")}
        self.assertTrue(anchors >= set(POLICIES))
        self.assertIn("平均黑月莉莉絲", details.decode())
        self.assertIn("宿命點", details.decode())

    def test_mean_point_is_not_a_minor_planet_selector_or_unknown_time_output(self):
        invalid = request()
        invalid["extended_objects"] = ["MeanBlackMoonLilith"]
        with self.assertRaises(OrchestrationInputError):
            normalize_request(invalid)
        invalid = request(["MeanBlackMoonLilith"])
        invalid["birth"]["local_datetime"] = "1750-04-15T10:24:00"
        with self.assertRaisesRegex(NatalPointError, "date outside"):
            run_request(invalid)
        unknown = request()
        unknown["birth"].pop("local_datetime")
        unknown["birth"].update(birth_time_certainty="unknown", local_date="1992-04-15")
        self.assertFalse(set(row["object_id"] for row in natal(run_request(unknown))["facts"]["objects"])
                         .intersection({"MeanBlackMoonLilith", "Vertex"}))

    def test_extended_ephemeris_provider_emits_required_exact_data_commit(self):
        from unittest.mock import patch
        from tools import astrology_extended_ephemeris as ephemeris
        from tools.astrology_runtime import EXTENDED_EPHEMERIS_DATA_COMMIT
        # No network, artifact download, or change to the existing calculated row.
        # The integration acceptance used the real pinned shard.
        fact = {"object_id": "Ceres", "exact_data_commit": ephemeris.EXACT_DATA_COMMIT}
        with patch.object(ephemeris, "evaluate_object", return_value=fact), patch.object(
            ephemeris, "load_manifest", return_value=(None, {"source": {
                "provider": "test-only", "observed_signature": "test-only",
            }}),
        ):
            rows, provider = ephemeris.build_extended_object_rows(["Ceres"], "1992-04-15T00:00:00+00:00")
        self.assertEqual(EXTENDED_EPHEMERIS_DATA_COMMIT, provider["exact_data_commit"])
        self.assertEqual(EXTENDED_EPHEMERIS_DATA_COMMIT, rows[0]["exact_data_commit"])
