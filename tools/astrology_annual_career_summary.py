#!/usr/bin/env python3
"""Opt-in Taipei civil-year Mars/tenth-house facts and one admitted reflection."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import Any

from tools.astrology_annual_timeline import TAIPEI, _from_utc, _iso_utc, _year_bounds
from tools.astrology_interpretation_handoff import (
    MARS_TENTH_CLAIM, MARS_TENTH_REGISTRY, MARS_TENTH_UNSUPPORTED, build_handoff,
)
from tools.astrology_orchestrator import run_request
from tools.astrology_output_guard import ATTESTATION_KEYS, build_output
from tools.astrology_reading_pipeline import _loaded_place_resolution_errors

NATAL_PROVIDER = "astronomy-engine-natal-v1"
TRANSIT_PROVIDER = "astronomy-engine-transit-v1"
CLAIM = {"registry_record_id": MARS_TENTH_REGISTRY, "claim_id": MARS_TENTH_CLAIM}


def build_request(natal_request: Any, year: int) -> dict[str, Any]:
    if not isinstance(natal_request, dict) or natal_request.get("reading_mode") != "natal":
        raise ValueError("provide a natal astrology_reading_request")
    if set(natal_request) - {"schema_name", "schema_version", "reading_mode", "subject_ref", "birth"}:
        raise ValueError("the natal seed must not include transit, extended points or interpretation options")
    birth = natal_request.get("birth")
    if not isinstance(birth, dict) or birth.get("birth_time_certainty") != "exact":
        raise ValueError("annual career summary requires exact birth time")
    if birth.get("house_system", "Placidus") != "Placidus":
        raise ValueError("annual career summary requires Placidus")
    start, end = _year_bounds(year)
    return {
        **natal_request, "reading_mode": "transit",
        "transit": {
            "start_utc": _iso_utc(start), "end_utc": _iso_utc(end),
            "moving_bodies": ["Mars"],
            "include_transit_to_natal": False, "include_ingresses": False,
            "include_stations": True, "include_house_ingresses": True,
        },
    }


def _verified_events(run: dict[str, Any], year: int) -> tuple[list[dict[str, Any]], list[datetime]]:
    if run["status"] != "admitted" or any(
        run["runtime_gates"][kind]["status"] != "admitted" for kind in ("natal", "transit")
    ):
        raise ValueError("annual career summary requires admitted natal and transit Fact Gates")
    natal, transit = (run["fact_bundles"][kind] for kind in ("natal", "transit"))
    provider = transit["provider"]
    if (natal["provider"]["provider_id"], provider["provider_id"],
            provider["natal_source_provider"]) != (NATAL_PROVIDER, TRANSIT_PROVIDER, NATAL_PROVIDER):
        raise ValueError("annual career summary requires the paired portable providers")
    start, end = _year_bounds(year)
    if (_from_utc(provider["search_start_utc"]), _from_utc(provider["search_end_utc"])) != (start, end):
        raise ValueError("provider search does not cover the requested Taipei civil year")
    config = run["normalized_request"]["transit"]
    if (config["moving_bodies"] != ["Mars"]
            or config["include_house_ingresses"] is not True or config["include_stations"] is not True
            or any(provider["event_families"].get(key) is not True for key in ("house_ingresses", "stations"))):
        raise ValueError("provider did not establish Mars house crossing and station search")

    rows, stations = [], []
    for fact in transit["facts"]["events"]:
        if fact.get("moving_body") != "Mars":
            continue
        kind = fact.get("event_kind")
        if kind == "station":
            stations.append(_from_utc(fact["exact_time_utc"]))
        if kind == "house_ingress" and 10 in (fact["from_house"], fact["to_house"]):
            instant = _from_utc(fact["exact_time_utc"])
            if start <= instant < end:
                rows.append((instant, fact))
    rows.sort(key=lambda row: (row[0], row[1]["fact_id"]))
    return [
        {"taipei_time": instant.astimezone(TAIPEI).isoformat(), "exact_time_utc": fact["exact_time_utc"],
         **{key: fact[key] for key in ("fact_id", "from_house", "to_house", "motion_direction")}}
        for instant, fact in rows
    ], stations


def run_summary(
    natal_request: Any, year: int, *, repo_root: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any] | None]:
    request = build_request(natal_request, year)
    run = run_request(request, host_family="portable")
    rows, stations = _verified_events(run, year)
    report = {
        "schema_name": "astrology_annual_career_summary", "schema_version": "1.0.0",
        "year": year, "timezone": str(TAIPEI),
        "search_start_utc": request["transit"]["start_utc"],
        "search_end_exclusive_utc": request["transit"]["end_utc"],
        "provider": TRANSIT_PROVIDER, "station_search": True, "status": "facts_only",
        "crossings": rows, "reflection_status": "no_crossings" if not rows else "no_unique_pair_in_year",
        "guarded_output": None,
    }
    if len(rows) != 2:
        return report, run, None

    entry, leave = (_from_utc(row["exact_time_utc"]) for row in rows)
    # The existing tenth-house claim checks the boundaries. Apply the stronger
    # no-station rule here, without changing ordinary tenth-house interpretation.
    if any(entry <= when <= leave for when in stations):
        report["reflection_status"] = "station_in_interval"
        return report, run, None

    refs = [{"bundle": "transit", "fact_id": row["fact_id"]} for row in rows]
    qid = f"annual-mars-tenth-house-{year}"
    handoff = build_handoff(run, {
        "schema_name": "astrology_interpretation_request", "schema_version": "1.0.0",
        "question_id": qid, "question": f"{year} 年火星行經本命第十宮：職涯目標的象徵性反思。",
        "fact_refs": refs, "claim_requests": [{**CLAIM, "fact_refs": refs}],
    }, repo_root=repo_root)
    if (handoff["status"] != "ready_for_bounded_interpretation"
            or handoff["interpretation_allowed"] is not True):
        raise ValueError("annual career interpretation handoff was not admitted")
    claims = handoff["selected_claims"]
    if not claims:
        if not any(item["factor"] == MARS_TENTH_UNSUPPORTED for item in handoff["unsupported_factors"]):
            raise ValueError("missing canonical tenth-house admission decision")
        report["reflection_status"] = "canonical_window_not_admitted"
        return report, run, handoff
    if len(claims) != 1 or any(claims[0].get(key) != value for key, value in CLAIM.items()):
        raise ValueError("unexpected annual career claim")

    guarded = build_output(handoff, {
        "schema_name": "astrology_output_draft", "schema_version": "1.0.0", "question_id": qid,
        "conclusion": {"text": f"{year} 年火星與本命第十宮的已驗證穿越如下。",
                       "fact_refs": refs, "claim_refs": []},
        "evidence": [{
            "text": f"台灣時間 {row['taipei_time']}：第 {row['from_house']} 宮 → 第 {row['to_house']} 宮。",
            "fact_refs": [ref], "claim_refs": [],
        } for row, ref in zip(rows, refs)] + [{
            "text": claims[0]["normalized_statement"], "fact_refs": refs, "claim_refs": [CLAIM],
        }],
        "pre_send_attestations": {key: True for key in ATTESTATION_KEYS},
    })
    if guarded["status"] != "ready_for_user" or guarded["output_allowed"] is not True:
        raise ValueError("annual career output was not admitted")
    report.update(status="reflected", reflection_status="admitted", guarded_output=guarded)
    return report, run, handoff


def _save(directory: Path, name: str, data: dict[str, Any]) -> None:
    with (directory / name).open("x", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="One bounded career reflection for a Taipei civil year.")
    parser.add_argument("natal_request", type=Path, help="Standard exact-time natal request JSON")
    parser.add_argument("--year", required=True, type=int)
    parser.add_argument("--output-dir", required=True, type=Path, help="New, private output directory")
    args = parser.parse_args()
    try:
        if args.output_dir.exists() or args.output_dir.is_symlink():
            raise ValueError("output directory already exists; will not overwrite it")
        report, calculation, handoff = run_summary(
            json.loads(args.natal_request.read_text(encoding="utf-8")), args.year,
        )
        args.output_dir.mkdir(mode=0o700)
        _save(args.output_dir, "calculation.json", calculation)
        if handoff is not None:
            _save(args.output_dir, "interpretation_handoff.json", handoff)
        _save(args.output_dir, "summary.json", report)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, *_loaded_place_resolution_errors()) as exc:
        print(f"Annual career summary not generated: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({
        "status": report["status"], "year": args.year, "reflection_status": report["reflection_status"],
        "crossing_count": len(report["crossings"]), "summary": str(args.output_dir / "summary.json"),
        "calculation_record": str(args.output_dir / "calculation.json"),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
