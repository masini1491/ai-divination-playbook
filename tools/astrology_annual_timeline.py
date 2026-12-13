"""Export a Taiwan civil-year timeline from the admitted Astrology transit runner.

This is a facts-only projection. It never supplies ephemeris facts, adjusts
provider event times, or invokes the interpretation layer.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any, Collection, Sequence
from zoneinfo import ZoneInfo

from tools.astrology_orchestrator import BODY_NAMES, run_request
from tools.astrology_runtime import MAJOR_ASPECT_ORBS

TAIPEI = ZoneInfo("Asia/Taipei")
MOVING_BODIES = tuple(body for body in BODY_NAMES if body != "NorthNode")
COLUMNS = (
    "台灣時間", "UTC 原始時間", "行運天體", "事件", "明細", "行進方向",
    "相位通過序列", "年內逆行重返", "本次事件 ID", "較早通過事件 ID",
)
BODY_LABELS = {
    "Sun": "太陽", "Moon": "月亮", "Mercury": "水星", "Venus": "金星",
    "Mars": "火星", "Jupiter": "木星", "Saturn": "土星", "Uranus": "天王星",
    "Neptune": "海王星", "Pluto": "冥王星", "NorthNode": "北交點",
}
ASPECT_LABELS = {"conjunction": "合相", "sextile": "六分相", "square": "四分相",
                 "trine": "三分相", "opposition": "對分相"}
MOTION_LABELS = {"direct": "順行", "retrograde": "逆行", "stationary": "停滯"}
TRANSITION_LABELS = {
    "direct_to_retrograde": "順行轉逆行", "retrograde_to_direct": "逆行轉順行",
    "unresolved": "停滯轉向未判定",
}


def _year_bounds(year: int) -> tuple[datetime, datetime]:
    if type(year) is not int or not 2 <= year <= 9998:
        raise ValueError("year must be an integer from 2 through 9998")
    start = datetime(year, 1, 1, tzinfo=TAIPEI).astimezone(timezone.utc)
    end = datetime(year + 1, 1, 1, tzinfo=TAIPEI).astimezone(timezone.utc)
    return start, end


def _selection(values: Sequence[str], allowed: Collection[str], low: int, high: int, label: str) -> list[str]:
    chosen = list(values)
    if (not low <= len(chosen) <= high
            or any(not isinstance(value, str) or value not in allowed for value in chosen)
            or len(set(chosen)) != len(chosen)):
        raise ValueError(f"{label} requires {low}–{high} distinct supported choices")
    return chosen


def _iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _from_utc(value: str) -> datetime:
    out = datetime.fromisoformat(value)
    if out.utcoffset() is None or out.utcoffset().total_seconds() != 0:
        raise ValueError("admitted event must have an explicit UTC timestamp")
    return out


def build_annual_request(
    natal_request: dict[str, Any],
    year: int,
    *,
    moving_bodies: Sequence[str],
    natal_targets: Sequence[str],
    aspects: Sequence[str],
) -> dict[str, Any]:
    """Make a normal transit request. The existing runner owns validation and facts."""
    if not isinstance(natal_request, dict) or natal_request.get("reading_mode") != "natal":
        raise ValueError("provide a natal astrology_reading_request")
    birth = natal_request.get("birth")
    if not isinstance(birth, dict) or birth.get("birth_time_certainty") != "exact":
        raise ValueError("annual timeline with natal house crossings requires exact birth time")
    if set(natal_request) - {"schema_name", "schema_version", "reading_mode", "subject_ref", "birth"}:
        raise ValueError("the natal seed must not include transit, extended points or interpretation options")
    start, end = _year_bounds(year)
    return {
        **natal_request,
        "reading_mode": "transit",
        "transit": {
            "start_utc": _iso_utc(start),
            "end_utc": _iso_utc(end),
            "moving_bodies": _selection(moving_bodies, MOVING_BODIES, 2, 3, "moving bodies"),
            "natal_targets": _selection(natal_targets, BODY_NAMES, 1, 3, "natal targets"),
            "aspects": _selection(aspects, MAJOR_ASPECT_ORBS, 1, len(MAJOR_ASPECT_ORBS), "aspects"),
            "include_transit_to_natal": True,
            "include_stations": True,
            "include_ingresses": False,
            "include_house_ingresses": True,
        },
    }


def _project_rows(run: dict[str, Any], year: int) -> list[tuple[str, ...]]:
    """Reorder/display source events and label only in-year evidenced returns."""
    if run.get("status") != "admitted" or any(
        run.get("runtime_gates", {}).get(kind, {}).get("status") != "admitted"
        for kind in ("natal", "transit")
    ):
        raise ValueError("annual timeline requires admitted natal and transit Fact Gates")
    start, end = _year_bounds(year)
    transit = run["fact_bundles"]["transit"]
    provider = transit["provider"]
    if (_from_utc(provider["search_start_utc"]), _from_utc(provider["search_end_utc"])) != (start, end):
        raise ValueError("provider search does not cover the requested Taiwan civil year")
    events = [(_from_utc(fact["exact_time_utc"]), fact) for fact in transit["facts"]["events"]]
    events.sort(key=lambda row: (row[0], row[1]["fact_id"]))
    direct_hits: dict[tuple[Any, ...], list[tuple[datetime, str]]] = {}
    rows: list[tuple[str, ...]] = []
    for instant, event in events:
        if not start <= instant < end:
            continue  # Providers may return the inclusive end; the report is half-open.
        body, kind, fact_id = event["moving_body"], event["event_kind"], event["fact_id"]
        direction = event.get("motion_direction")
        return_key = None
        earlier = ""
        passage = ""
        if kind == "house_ingress":
            orig, dest = event["from_house"], event["to_house"]
            boundary = event["cusp_house_number"]
            label, detail = "本命宮界穿越", f"第 {orig} 宮 → 第 {dest} 宮"
            key = (kind, body, boundary, orig, dest)
            return_key = (kind, body, boundary, dest, orig)
        elif kind == "transit_to_natal":
            aspect, target = event["aspect"], event["natal_target"]
            label = "精確相位"
            detail = f"{ASPECT_LABELS[aspect]} 本命{BODY_LABELS[target]}"
            # The provider's passage count may group both signed aspect branches.
            key = return_key = (kind, body, target, aspect, event["aspect_branch_deg"] % 360)
            passage = f"{event['passage_index']} / {event['passage_count']}"
        elif kind == "station":
            label, detail = "停滯轉向", TRANSITION_LABELS[event["transition"]]
            key = None
        else:
            raise ValueError(f"unexpected event family for annual timeline: {kind}")
        if direction == "direct" and key is not None:
            direct_hits.setdefault(key, []).append((instant, fact_id))
        elif direction == "retrograde" and return_key is not None:
            earlier = next((fid for when, fid in reversed(direct_hits.get(return_key, []))
                            if when < instant), "")
        rows.append((
            instant.astimezone(TAIPEI).isoformat(), event["exact_time_utc"], BODY_LABELS[body],
            label, detail, MOTION_LABELS[direction] if direction is not None else "", passage,
            "是" if earlier else "", fact_id, earlier,
        ))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a Taiwan civil-year Astrology transit timeline (facts only).")
    parser.add_argument("natal_request", type=Path, help="Standard exact-time natal request JSON")
    parser.add_argument("--year", required=True, type=int)
    parser.add_argument("--moving-body", action="append", choices=MOVING_BODIES, required=True)
    parser.add_argument("--natal-target", action="append", choices=BODY_NAMES, required=True)
    parser.add_argument("--aspect", action="append", choices=tuple(MAJOR_ASPECT_ORBS), required=True)
    parser.add_argument("--host-family", choices=("chatgpt", "portable"), default="portable")
    parser.add_argument("--output-dir", type=Path, required=True, help="New, private output directory")
    args = parser.parse_args()
    try:
        if args.output_dir.exists() or args.output_dir.is_symlink():
            raise ValueError("output directory already exists; will not overwrite it")
        request = build_annual_request(
            json.loads(args.natal_request.read_text(encoding="utf-8")),
            args.year, moving_bodies=args.moving_body, natal_targets=args.natal_target, aspects=args.aspect,
        )
        run = run_request(request, host_family=args.host_family)
        rows = _project_rows(run, args.year)
        args.output_dir.mkdir(mode=0o700)
        with (args.output_dir / "timeline.csv").open("x", encoding="utf-8-sig", newline="") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(COLUMNS)
            writer.writerows(rows)
        with (args.output_dir / "calculation.json").open("x", encoding="utf-8") as run_file:
            json.dump(run, run_file, ensure_ascii=False, indent=2)
            run_file.write("\n")
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f"Annual timeline not generated: {exc}", file=sys.stderr)
        return 1
    metadata = run["fact_bundles"]["transit"]["provider"]
    print(json.dumps({
        "status": "rendered_fact_only", "year": args.year, "timezone": str(TAIPEI),
        "event_count": len(rows), "retrograde_return_count": sum(bool(row[-1]) for row in rows),
        "provider_id": metadata["provider_id"],
        "effective_backend_summary": metadata.get("effective_backend_summary"),
        "timeline": str(args.output_dir / "timeline.csv"),
        "calculation_record": str(args.output_dir / "calculation.json"),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
