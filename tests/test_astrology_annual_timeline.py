from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.astrology_annual_timeline import (
    _from_utc,
    _project_rows,
    _render_calendar,
    _year_bounds,
    build_annual_request,
    main,
)

START = "2026-12-31T16:00:00Z"
END = "2027-12-31T16:00:00Z"


def natal_request():
    return {
        "schema_name": "astrology_reading_request", "schema_version": "1.0.0",
        "reading_mode": "natal", "subject_ref": "synthetic-annual",
        "birth": {
            "local_datetime": "1992-04-15T01:00:00", "birth_time_certainty": "exact",
            "house_system": "Placidus",
            "location": {"coordinates": {
                "latitude": 25.04, "longitude": 121.56, "timezone_name": "Asia/Taipei",
            }},
        },
    }


def project(*events):
    return {
        "status": "admitted",
        "runtime_gates": {"natal": {"status": "admitted"}, "transit": {"status": "admitted"}},
        "fact_bundles": {"transit": {
            "provider": {"search_start_utc": START, "search_end_utc": END, "provider_id": "synthetic"},
            "facts": {"events": list(events)},
        }},
    }


def house(fact_id, time, motion, origin=9, destination=10, cusp=10, body="Mars"):
    return {
        "fact_id": fact_id, "event_kind": "house_ingress", "exact_time_utc": time,
        "moving_body": body, "motion_direction": motion, "from_house": origin,
        "to_house": destination, "cusp_house_number": cusp,
    }


def aspect(fact_id, time, motion, branch, index, count, body="Jupiter", target="Sun"):
    return {
        "fact_id": fact_id, "event_kind": "transit_to_natal", "exact_time_utc": time,
        "moving_body": body, "motion_direction": motion, "natal_target": target,
        "aspect": "square", "aspect_branch_deg": branch, "passage_index": index, "passage_count": count,
    }


class AnnualTimelineRequestTests(unittest.TestCase):
    def request(self, source=None, year=2027, moving=("Mars", "Jupiter"),
                targets=("Sun",), aspects=("square",)):
        return build_annual_request(natal_request() if source is None else source, year,
                                    moving_bodies=moving, natal_targets=targets, aspects=aspects)

    def test_taipei_year_bounds_and_canonical_events(self):
        source = natal_request()
        transit = self.request(source)["transit"]
        self.assertEqual((START, END), (transit["start_utc"], transit["end_utc"]))
        self.assertEqual(["Mars", "Jupiter"], transit["moving_bodies"])
        self.assertEqual(["Sun"], transit["natal_targets"])
        self.assertEqual(["square"], transit["aspects"])
        self.assertTrue(all(transit[x] for x in ("include_house_ingresses", "include_transit_to_natal", "include_stations")))
        self.assertFalse(transit["include_ingresses"])
        self.assertEqual("natal", source["reading_mode"])
        self.assertNotIn("transit", source)

    def test_civil_year_uses_leap_year_length(self):
        a, b = _year_bounds(2028)
        self.assertEqual(timedelta(days=366), b - a)

    def test_reject_non_exact_birth_time_before_running(self):
        for certainty in ("approximate", "unknown", None):
            with self.subTest(certainty=certainty):
                req = natal_request()
                req["birth"]["birth_time_certainty"] = certainty
                with self.assertRaisesRegex(ValueError, "requires exact"):
                    self.request(req)

    def test_reject_wrong_seed_and_unused_options(self):
        for key, value in (("reading_mode", "transit"), ("natal_points", ["Vertex"]), ("transit", {})):
            with self.subTest(key=key):
                req = natal_request()
                req[key] = value
                with self.assertRaises(ValueError):
                    self.request(req)

    def test_reject_bad_selections_and_invalid_year(self):
        for values in (
            {"moving": ("Mars",)}, {"moving": ("Mars", "Mars")},
            {"moving": ("Mars", "Jupiter", "Mercury", "Venus")},
            {"moving": ("Mars", "NorthNode")}, {"targets": ()},
            {"targets": ("Sun", "Vertex")}, {"aspects": ("sextile", "sextile")},
            {"aspects": ("quintile",)}, {"year": 9999}, {"year": True},
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.request(**values)


class AnnualTimelineProjectionTests(unittest.TestCase):
    def test_half_open_taipei_year_sorted_on_full_utc_time(self):
        result = _project_rows(project(
            house("end", END, "direct"),
            house("subsecond", "2027-01-01T00:10:00.001Z", "direct"),
            house("whole-second", "2027-01-01T00:10:00Z", "direct"),
            house("start", START, "direct"),
            house("before", "2026-12-31T15:59:59.999999Z", "direct"),
        ), 2027)
        self.assertEqual(["start", "whole-second", "subsecond"], [row[-2] for row in result])
        self.assertEqual("2027-01-01T00:00:00+08:00", result[0][0])
        self.assertEqual("2027-01-01T00:10:00.001Z", result[-1][1])

    def test_admission_and_year_are_fail_closed(self):
        for plane in ("natal", "transit"):
            run = project()
            run["runtime_gates"][plane]["status"] = "rejected"
            with self.assertRaisesRegex(ValueError, "Fact Gates"):
                _project_rows(run, 2027)
        with self.assertRaisesRegex(ValueError, "Taiwan civil year"):
            _project_rows(project(), 2028)
        with self.assertRaisesRegex(ValueError, "explicit UTC"):
            _from_utc("2027-03-03T12:00:00+08:00")

    def test_house_return_needs_same_body_boundary_and_reversed_crossing(self):
        rows = _project_rows(project(
            house("early-retrograde", "2027-01-03T00:00:00Z", "retrograde", 10, 9),
            house("direct", "2027-02-03T00:00:00Z", "direct"),
            house("return", "2027-03-03T00:00:00Z", "retrograde", 10, 9),
            house("other-boundary", "2027-04-03T00:00:00Z", "retrograde", 10, 9, cusp=9),
            house("other-body", "2027-05-03T00:00:00Z", "retrograde", 10, 9, body="Jupiter"),
            house("same-direction", "2027-06-03T00:00:00Z", "retrograde"),
        ), 2027)
        self.assertEqual([("return", "direct")], [(row[-2], row[-1]) for row in rows if row[-1]])
        self.assertEqual("逆行", rows[0][5])
        self.assertEqual("", rows[0][-3])

    def test_aspect_return_needs_same_signed_branch_and_target(self):
        rows = _project_rows(project(
            aspect("direct", "2027-02-03T00:00:00Z", "direct", 90.0, 1, 4),
            aspect("different-branch", "2027-03-03T00:00:00Z", "retrograde", -90.0, 2, 4),
            aspect("same-branch", "2027-04-03T00:00:00Z", "retrograde", 90.0, 3, 4),
            aspect("different-target", "2027-05-03T00:00:00Z", "retrograde", 90.0, 1, 1, target="Moon"),
            aspect("forward-again", "2027-06-03T00:00:00Z", "direct", 90.0, 4, 4),
        ), 2027)
        self.assertEqual([("same-branch", "direct")], [(row[-2], row[-1]) for row in rows if row[-1]])
        self.assertEqual(["1 / 4", "2 / 4", "3 / 4", "1 / 1", "4 / 4"], [row[6] for row in rows])

    def test_same_instant_never_counts_as_earlier_passage(self):
        t = "2027-02-03T00:00:00Z"
        self.assertFalse(_project_rows(project(
            aspect("a-direct", t, "direct", 90, 1, 2),
            aspect("b-retrograde", t, "retrograde", 90, 2, 2),
        ), 2027)[-1][-1])

    def test_station_and_empty_window_do_not_invent_returns(self):
        self.assertEqual([], _project_rows(project(), 2027))
        row = _project_rows(project({
            "event_kind": "station", "fact_id": "station", "moving_body": "Jupiter",
            "exact_time_utc": "2027-04-03T00:00:00Z", "transition": "direct_to_retrograde",
        }), 2027)[0]
        self.assertEqual(("停滯轉向", "順行轉逆行"), row[3:5])
        self.assertEqual("", row[-1])

    def test_unknown_event_family_rejected(self):
        with self.assertRaisesRegex(ValueError, "unexpected event family"):
            _project_rows(project({
                "event_kind": "unexpected", "fact_id": "unexpected", "moving_body": "Jupiter",
                "exact_time_utc": "2027-04-03T00:00:00Z",
            }), 2027)


class AnnualTimelineCalendarTests(unittest.TestCase):
    created = datetime(2026, 12, 14, 9, 50, tzinfo=timezone.utc)

    @staticmethod
    def unfold(data):
        return data.replace(b"\r\n ", b"").decode("utf-8").splitlines()

    def invocation(self, root, run, name, ics=False):
        seed = root / "natal.json"
        seed.write_text(json.dumps(natal_request()), encoding="utf-8")
        out = root / name
        args = ["timeline", str(seed), "--year", "2027", "--moving-body", "Mars",
                "--moving-body", "Jupiter", "--natal-target", "Sun", "--aspect",
                "square", "--output-dir", str(out)]
        with patch.object(sys, "argv", args + (["--ics"] if ics else [])), \
                patch("tools.astrology_annual_timeline.run_request", return_value=run) as provider, \
                redirect_stdout(StringIO()) as stdout, redirect_stderr(StringIO()) as stderr:
            exit_code = main()
        return out, exit_code, stdout.getvalue(), stderr.getvalue(), provider.call_count

    def test_calendar_projects_each_admitted_row_as_a_transparent_utc_event(self):
        flow = project(
            house("first-crossing", "2027-02-03T00:00:00.123456Z", "direct"),
            house("return-crossing", "2027-03-03T00:00:00Z", "retrograde", 10, 9),
            aspect("aspect", "2027-04-03T00:00:00Z", "direct", 90.0, 1, 2),
            {"event_kind": "station", "fact_id": "station", "moving_body": "Jupiter",
             "exact_time_utc": "2027-05-03T00:00:00Z", "transition": "direct_to_retrograde"},
        )
        lines = self.unfold(_render_calendar(_project_rows(flow, 2027), created_at=self.created))
        self.assertEqual(("BEGIN:VCALENDAR", "END:VCALENDAR"), (lines[0], lines[-1]))
        self.assertEqual(4, lines.count("BEGIN:VEVENT"))
        self.assertEqual(4, lines.count("END:VEVENT"))
        self.assertEqual(4, lines.count("TRANSP:TRANSPARENT"))
        self.assertIn("DTSTART:20270203T000000Z", lines)
        self.assertIn("DTSTAMP:20261214T095000Z", lines)
        self.assertIn("UTC 原始時間：2027-02-03T00:00:00.123456Z", "\n".join(lines))
        self.assertIn("台灣時間：2027-02-03T08:00:00.123456+08:00", "\n".join(lines))
        self.assertIn("較早通過事件 ID：first-crossing", "\n".join(lines))
        self.assertFalse(any(s.startswith(("DTEND:", "DURATION:", "ATTENDEE:", "ORGANIZER:")) or
                             s == "BEGIN:VALARM" for s in lines))

    def test_same_fact_uid_survives_reexport_but_equal_second_does_not_collapse_facts(self):
        rows = _project_rows(project(
            house("a", "2027-02-03T00:00:00.100Z", "direct"),
            house("b", "2027-02-03T00:00:00.200Z", "direct"),
        ), 2027)
        once = self.unfold(_render_calendar(rows, created_at=self.created))
        twice = self.unfold(_render_calendar(rows, created_at=self.created + timedelta(hours=1)))
        uid = [s for s in once if s.startswith("UID:")]
        self.assertEqual(uid, [s for s in twice if s.startswith("UID:")])
        self.assertEqual(2, len(set(uid)))
        self.assertEqual(2, once.count("DTSTART:20270203T000000Z"))

    def test_fold_is_utf8_safe_and_text_cannot_inject_properties(self):
        hostile_id = "至多七十五位元組" * 25 + "\\;，,\r\nATTENDEE:bad"
        rows = _project_rows(project(house(hostile_id, "2027-02-03T00:00:00Z", "direct")), 2027)
        calendar = _render_calendar(rows, created_at=self.created)
        self.assertTrue(calendar.endswith(b"END:VCALENDAR\r\n"))
        self.assertNotIn(b"\n", calendar.replace(b"\r\n", b""))
        lines = calendar.split(b"\r\n")
        self.assertLessEqual(max(map(len, lines)), 75)
        self.assertGreater(sum(s.startswith(b" ") for s in lines), 2)
        for s in lines:
            s.decode("utf-8")
        unfolded = self.unfold(calendar)
        self.assertFalse(any(s.startswith("ATTENDEE:") for s in unfolded))
        self.assertIn("\\\\\\;，\\,\\nATTENDEE:bad", "\n".join(unfolded))

    def test_exact_duplicate_fact_is_rejected(self):
        rows = _project_rows(project(house("a", "2027-02-03T00:00:00Z", "direct")), 2027)
        with self.assertRaisesRegex(ValueError, "duplicate fact"):
            _render_calendar(rows * 2, created_at=self.created)

    def test_cli_opt_in_preserves_exact_csv_json_and_omits_private_seed(self):
        data = project(house("a", "2027-02-03T00:00:00Z", "direct"))
        with TemporaryDirectory() as root:
            a, exit_a, stdout_a, stderr_a, calls_a = self.invocation(Path(root), data, "default")
            b, exit_b, stdout_b, stderr_b, calls_b = self.invocation(Path(root), data, "calendar", True)
            self.assertEqual((0, 0, "", "", 1, 1), (exit_a, exit_b, stderr_a, stderr_b, calls_a, calls_b))
            self.assertEqual({"timeline.csv", "calculation.json"}, {p.name for p in a.iterdir()})
            self.assertEqual({"timeline.csv", "calculation.json", "timeline.ics"}, {p.name for p in b.iterdir()})
            for name in ("timeline.csv", "calculation.json"):
                self.assertEqual((a/name).read_bytes(), (b/name).read_bytes())
            self.assertNotIn("calendar", json.loads(stdout_a))
            self.assertEqual(str(b/"timeline.ics"), json.loads(stdout_b)["calendar"])
            content = (b/"timeline.ics").read_bytes()
            self.assertNotIn(b"synthetic-annual", content)
            self.assertNotIn(b"1992-04-15", content)

    def test_empty_success_is_not_failure_or_fake_icalendar(self):
        self.assertIsNone(_render_calendar([], created_at=self.created))
        with TemporaryDirectory() as root:
            out, code, stdout, stderr, calls = self.invocation(Path(root), project(), "empty", True)
            self.assertEqual((0, "", 1), (code, stderr, calls))
            self.assertEqual(0, json.loads(stdout)["event_count"])
            self.assertIsNone(json.loads(stdout)["calendar"])
            self.assertEqual({"timeline.csv", "calculation.json"}, {p.name for p in out.iterdir()})

    def test_no_export_before_fact_gates_and_no_overwrite(self):
        with TemporaryDirectory() as root:
            out, code, stdout, stderr, calls = self.invocation(Path(root), {"status": "rejected"}, "bad", True)
            self.assertEqual((1, "", 1), (code, stdout, calls))
            self.assertIn("Fact Gates", stderr)
            self.assertFalse(out.exists())
            out.mkdir()
            (out/"timeline.ics").write_bytes(b"existing")
            _, code, _, stderr, calls = self.invocation(Path(root), project(), "bad", True)
            self.assertEqual((1, 0, b"existing"), (code, calls, (out/"timeline.ics").read_bytes()))
            self.assertIn("will not overwrite", stderr)


if __name__ == "__main__":
    unittest.main()
