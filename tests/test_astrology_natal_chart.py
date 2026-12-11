"""Renderer tests use only synthetic birth inputs and admitted run results."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from tools.astrology_natal_chart import ChartRefusal, LABELS, NAMES, render_chart
from tools.astrology_orchestrator import run_request

SVG = "{http://www.w3.org/2000/svg}"
ROOT = Path(__file__).resolve().parents[1]


class NatalChartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Chosen synthetic data with no corresponding real person.
        req = {
            "schema_name": "astrology_reading_request", "schema_version": "1.0.0",
            "reading_mode": "natal", "subject_ref": "synthetic-svg-fixture",
            "birth": {
                "birth_time_certainty": "exact", "local_datetime": "1992-04-15T10:24:00",
                "location": {"coordinates": {
                    "latitude": 25.04, "longitude": 121.56, "timezone_name": "Asia/Taipei",
                }},
            },
        }
        cls.exact = run_request(req)
        req["birth"]["birth_time_certainty"] = "approximate"
        req["birth"]["house_system"] = "Whole Sign"
        cls.approx = run_request(req)
        req["birth"].update(birth_time_certainty="unknown", local_date="1992-04-15", house_system=None)
        del req["birth"]["local_datetime"]
        cls.unknown = run_request(req)

    def test_chart_and_draw_are_the_same_deterministic_static_svgs(self):
        first = render_chart(self.exact, intent="chart")
        self.assertEqual(first, render_chart(self.exact, intent="draw"))
        source = copy.deepcopy(self.exact)
        source["normalized_request"]["subject_ref"] = "not output as private data"
        self.assertEqual(first, render_chart(source, intent="chart"))
        for doc in first:
            root = ET.fromstring(doc)
            self.assertEqual(root.tag, SVG + "svg")
            self.assertEqual(root.attrib["width"], "390")
            self.assertIsNotNone(root.find(SVG + "desc"))
            self.assertTrue(all(n.tag.split("}")[-1] in
                                {"svg", "title", "desc", "text", "rect", "circle", "line", "path", "g"}
                                for n in root.iter()))
            self.assertNotIn(b"1992-04-15", doc)
            self.assertNotIn(b"synthetic-svg-fixture", doc)
            self.assertNotIn(b"href=", doc)

    def test_circle_anchors_parameter_rows_and_aspects_reflect_input(self):
        facts = self.exact["fact_bundles"]["natal"]["facts"]
        overview, detail = map(ET.fromstring, render_chart(self.exact, intent="chart"))
        angles = {"Ascendant", "Midheaven", "Descendant", "ImumCoeli"}
        anchors = {n.attrib["data-object"]: float(n.attrib["data-longitude"])
                   for n in overview.findall(SVG + "g")}
        self.assertEqual(anchors, {row["object_id"]: row["longitude_deg"] for row in facts["objects"]
                                   if row["object_id"] not in angles})
        words = [n.text for n in detail.findall(SVG + "text")]
        for i in range(1, 13):
            row = next(h for h in facts["houses"] if h["house_number"] == i)
            d, m = divmod(int(row["sign_degree"] * 60), 60)
            degree = f"{d:02d}°{m:02d}′"
            self.assertTrue(any(words[j] == f"第 {i} 宮" and words[j + 2] == degree
                                for j in range(len(words) - 2)))
        ids = {row["fact_id"]: LABELS[row["object_id"]] for row in facts["objects"]}
        for row in facts["aspects"]:
            label = f"{ids[row['left_ref']]}／{ids[row['right_ref']]}"
            d, m = divmod(int(row["orb_deg"] * 60), 60)
            self.assertEqual(words[words.index(label) + 2], f"{d:02d}°{m:02d}′")
        self.assertIn("Placidus", "".join(words))

    def test_approximate_whole_sign_is_disclosed_on_both_views(self):
        for doc in render_chart(self.approx, intent="chart"):
            self.assertIn("Whole Sign", doc.decode())
            self.assertIn("出生時間為估計", doc.decode())
            self.assertNotIn("Placidus", doc.decode())

    def test_unknown_time_is_not_drawn(self):
        with self.assertRaisesRegex(ChartRefusal, "NO_KNOWN_BIRTH_TIME"):
            render_chart(self.unknown, intent="chart")

    def test_text_only_and_interpretation_skip_before_loading_chart(self):
        self.assertIsNone(render_chart(None, intent="draw", text_only=True))
        self.assertIsNone(render_chart(None, intent="interpretation"))

    def test_reject_transit_non_provider_and_unverified_claims(self):
        for mutate, reason in (
            (lambda r: r["normalized_request"].update(reading_mode="transit"), "NOT_NATAL"),
            (lambda r: r["fact_bundles"]["natal"].update(fact_source="user_supplied_structured_export"),
             "NO_VERIFIED_PROVIDER_FACTS"),
            (lambda r: r["runtime_gates"]["natal"].update(status="rejected"), "FACT_GATE_NOT_ADMITTED"),
            (lambda r: r["fact_bundles"]["natal"]["facts"]["objects"][0].update(longitude_deg=[]),
             "INCOMPLETE_CHART_GEOMETRY"),
            (lambda r: r["fact_bundles"]["natal"]["facts"]["houses"].pop(), "INCOMPLETE_HOUSES"),
        ):
            with self.subTest(reason=reason):
                run = copy.deepcopy(self.exact)
                mutate(run)
                with self.assertRaisesRegex(ChartRefusal, reason):
                    render_chart(run, intent="chart")

    def test_cli_writes_two_hash_verified_files_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src, out = root / "natal.json", root / "out"
            raw = json.dumps(self.exact, ensure_ascii=False).encode()
            src.write_bytes(raw)
            cmd = [sys.executable, "-I", "-S", "-B", "-c",
                   "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); "
                   "runpy.run_module('tools.astrology_natal_chart',run_name='__main__')",
                   str(ROOT), str(src), str(out), "--intent", "chart"]
            result = subprocess.run(cmd, capture_output=True, check=False)
            self.assertEqual((result.returncode, result.stderr), (0, b""))
            evidence = json.loads(result.stdout)
            self.assertEqual(evidence["status"], "rendered")
            self.assertEqual(evidence["input_sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(sorted(p.name for p in out.iterdir()), sorted(NAMES))
            for row in evidence["files"]:
                data = (out / row["name"]).read_bytes()
                self.assertEqual((row["byte_size"], row["sha256"]), (len(data), hashlib.sha256(data).hexdigest()))
            before = {p.name: p.read_bytes() for p in out.iterdir()}
            result = subprocess.run(cmd, capture_output=True, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["status"], "not_rendered")
            self.assertEqual(before, {p.name: p.read_bytes() for p in out.iterdir()})

    def test_verified_bundle_can_render_with_no_installed_packages(self):
        from tools.build_astrology_core_bundle import OUTPUT, materialize
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cache = root / "cache"
            marker = materialize(json.loads(OUTPUT.read_bytes()), cache, "synthetic-transport-check")
            match = next(row for row in marker["files"] if row["path"] == "tools/astrology_natal_chart.py")
            renderer = cache / match["path"]
            self.assertEqual(hashlib.sha256(renderer.read_bytes()).hexdigest(), match["sha256"])
            src = root / "natal.json"
            src.write_text(json.dumps(self.exact), encoding="utf-8")
            out = root / "out"
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-c",
                 "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); "
                 "runpy.run_module('tools.astrology_natal_chart',run_name='__main__')",
                 str(cache), str(src), str(out), "--intent", "chart"],
                cwd=root, capture_output=True, check=False,
            )
            self.assertEqual((result.returncode, result.stderr), (0, b""))
            self.assertEqual(
                tuple((out / n).read_bytes() for n in NAMES),
                render_chart(self.exact, intent="chart"),
            )

    def test_cli_declines_unknown_and_text_only_without_artifacts(self):
        with tempfile.TemporaryDirectory() as td:
            src, out = Path(td) / "natal.json", Path(td) / "out"
            src.write_text(json.dumps(self.unknown), encoding="utf-8")
            cmd = [sys.executable, "-B", str(ROOT / "tools" / "astrology_natal_chart.py"),
                   str(src), str(out), "--intent", "chart"]
            result = subprocess.run(cmd, capture_output=True, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["reason"], "NO_KNOWN_BIRTH_TIME")
            self.assertFalse(out.exists())
            src.unlink()  # proves opt-out does not even read the run
            result = subprocess.run(cmd + ["--text-only"], capture_output=True, check=False)
            self.assertEqual((result.returncode, json.loads(result.stdout)["status"]), (0, "not_requested"))
            self.assertFalse(out.exists())

class AngularHouseDisplayTests(unittest.TestCase):
    @staticmethod
    def _run(system):
        return run_request({
            "schema_name": "astrology_reading_request", "schema_version": "1.0.0",
            "reading_mode": "natal", "subject_ref": "synthetic-angular-house",
            "birth": {
                "birth_time_certainty": "exact", "local_datetime": "1992-04-15T01:00:00",
                "house_system": system,
                "location": {"coordinates": {
                    "latitude": 25.04, "longitude": 121.56, "timezone_name": "Asia/Taipei",
                }},
            },
        })

    def test_placidus_cusps_vs_whole_sign_placements(self):
        for system, dsc, ic in (
            ("Placidus", "第 7 宮宮頭", "第 4 宮宮頭"),
            ("Whole Sign", "第 7 宮", "第 5 宮"),
        ):
            with self.subTest(system=system):
                run = self._run(system)
                before = copy.deepcopy(run)
                detail = ET.fromstring(render_chart(run, intent="chart")[1])
                labels = [n.text for n in detail.findall(SVG + "text")]
                self.assertEqual(labels[labels.index("下降") + 3], dsc)
                self.assertEqual(labels[labels.index("天底") + 3], ic)
                self.assertEqual(run, before)
