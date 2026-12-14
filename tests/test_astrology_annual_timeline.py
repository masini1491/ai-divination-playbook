from __future__ import annotations

from datetime import timedelta
import unittest

from tools.astrology_annual_timeline import (
    _from_utc,
    _project_rows,
    _year_bounds,
    build_annual_request,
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
            "provider": {"search_start_utc": START, "search_end_utc": END},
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


if __name__ == "__main__":
    unittest.main()
