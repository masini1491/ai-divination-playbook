"""Bounded recovery of empty natal focus for palace-only requests."""

import unittest

from tools.ziwei_runtime import run_ziwei_transport


PAIR_IDS = {
    "ZW-PAIR-WUQU-TIANXIANG-CAREER-001",
    "ZW-PAIR-WUQU-TIANXIANG-SIBLINGS-001",
}
WUQU_CORE = "ZW-B1-WUQU-CORE-001"


class ZiWeiPalaceOnlyFocusTests(unittest.TestCase):
    def read(self, subjects, *, day=2, hour="午", year=1999, month=1, sources=()):
        return run_ziwei_transport({
            "schema_name": "ziwei_reading_request",
            "schema_version": "1.0.0",
            "request_id": "synthetic-palace-only-focus",
            "temporal_scope": "natal_baseline",
            "birth": {
                "input_type": "normalized_lunar",
                "lunar_year": year,
                "lunar_month": month,
                "lunar_day": day,
                "hour_branch": hour,
                "calendar_provenance": "synthetic:palace-only-focus-test",
                "leap_month_identity": "not_leap",
            },
            "requested_subjects": subjects,
            "optional_modules": [],
            "enabled_source_ids": list(sources),
        })

    def assert_bounded_recovery(self, result, palace, expected_stars):
        interpretation = result["interpretation"]
        signals = interpretation["natal_synthesis_v1"]["focus_signals"]
        self.assertEqual({x["signal_type"] for x in signals}, {"bounded_l5_composition"})
        self.assertEqual({x["palace"] for x in signals}, {palace})
        self.assertEqual({x["star"] for x in signals}, expected_stars)
        self.assertEqual(set(result["calculation"]["palace_occupancy"][palace]["major_stars"]), expected_stars)
        self.assertFalse(PAIR_IDS.intersection(interpretation["selected_claim_ids"]))
        selected = interpretation["selected_claims"]
        self.assertEqual(
            {c["subject"] for c in selected if c["claim_type"] == "star_core"},
            expected_stars,
        )
        self.assertTrue(all(c["source_refs"] for c in selected if c["claim_type"] == "star_core"))

    def test_recover_career_only_without_inventing_a_same_palace_pair(self):
        r=self.read(["官祿宮"])
        self.assert_bounded_recovery(r, "官祿宮", {"武曲", "天府"})
        self.assertIn("天相", r["calculation"]["palace_occupancy"]["財帛宮"]["major_stars"])

    def test_recover_wealth_only_without_enabling_other_palaces_pair_rules(self):
        r=self.read(["財帛宮"], day=1, hour="申")
        self.assert_bounded_recovery(r, "財帛宮", {"武曲", "天相"})

    def test_confirmed_career_pair_already_has_focus_so_does_not_supplement(self):
        r=self.read(["官祿宮"], hour="辰")["interpretation"]
        self.assertEqual(
            r["natal_synthesis_v1"]["focus_signal_ids"],
            ["claim:ZW-PAIR-WUQU-TIANXIANG-CAREER-001"],
        )
        self.assertNotIn(WUQU_CORE, r["selected_claim_ids"])

    def test_confirmed_exact_star_palace_claim_already_has_focus(self):
        r=self.read(["命宮"], hour="未")["interpretation"]
        self.assertEqual(r["natal_synthesis_v1"]["focus_signal_ids"], ["claim:ZW-SP-WUQU-MING-001"])
        self.assertNotIn(WUQU_CORE, r["selected_claim_ids"])

    def test_source_filter_remains_authoritative(self):
        r=self.read(["官祿宮"], sources=["SRC-NANYANG-QUANSHU-PALACES"])["interpretation"]
        self.assertEqual(r["natal_synthesis_v1"]["focus_count"], 0)
        self.assertIn({"claim_id": WUQU_CORE, "reason": "source_not_enabled"}, r["omissions"])

    def test_empty_palace_does_not_borrow_an_opposite_star(self):
        r=self.read(["命宮"], year=2000, month=5, day=8, hour="申")
        self.assertFalse(r["calculation"]["palace_occupancy"]["命宮"]["major_stars"])
        self.assertNotIn("star_core", {c["claim_type"] for c in r["interpretation"]["selected_claims"]})
        self.assertNotIn(
            "bounded_l5_composition",
            {c["signal_type"] for c in r["interpretation"]["natal_synthesis_v1"]["focus_signals"]},
        )

    def test_mixed_and_unknown_subjects_do_not_silently_trigger_recovery(self):
        for subjects in (["官祿宮", "財富走勢"], ["陌生宮位"]):
            with self.subTest(subjects=subjects):
                r=self.read(subjects)["interpretation"]
                self.assertEqual(r["natal_synthesis_v1"]["focus_count"], 0)
                self.assertNotIn(WUQU_CORE, r["selected_claim_ids"])
