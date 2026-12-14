#!/usr/bin/env python3
"""Index independent, bounded Taipei civil-year career summaries."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
from typing import Any

from tools.astrology_annual_career_summary import build_request, run_summary
from tools.astrology_annual_timeline import TAIPEI, _year_bounds
from tools.astrology_reading_pipeline import _loaded_place_resolution_errors

ANNUAL_SCHEMA = "astrology_annual_career_summary"
FIELDS = (
    "year", "status", "reason", "crossing_count", "start_taipei", "end_taipei",
    "summary", "calculation", "interpretation_handoff", "error_type",
)


def _years(start: int, end: int) -> range:
    _year_bounds(start)
    _year_bounds(end)
    if not 2 <= end - start + 1 <= 5:
        raise ValueError("specify a contiguous range of two to five years")
    return range(start, end + 1)


def _project(year: int, report: dict[str, Any], handoff: dict[str, Any] | None) -> dict[str, Any]:
    if (report["schema_name"], report["year"], report["timezone"]) != (ANNUAL_SCHEMA, year, str(TAIPEI)):
        raise ValueError("unexpected annual career summary identity")
    status, reason, rows = report["status"], report["reflection_status"], report["crossings"]
    guarded = report["guarded_output"]
    entry: dict[str, Any] = {
        "year": year, "status": status, "reason": reason, "crossing_count": len(rows),
        "summary": f"{year}/summary.json", "calculation": f"{year}/calculation.json",
    }
    if handoff is not None:
        entry["interpretation_handoff"] = f"{year}/interpretation_handoff.json"
    if status == "reflected":
        if (reason != "admitted" or len(rows) != 2 or handoff is None
                or guarded["status"] != "ready_for_user" or guarded["output_allowed"] is not True):
            raise ValueError("incomplete admitted annual career reflection")
        entry.update(
            start_taipei=rows[0]["taipei_time"], end_taipei=rows[1]["taipei_time"],
            fact_ids=[row["fact_id"] for row in rows],
        )
    elif status != "facts_only" or guarded is not None:
        raise ValueError("unexpected annual career output status")
    return entry


def _write(path: Path, value: dict[str, Any]) -> None:
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def run_index(
    natal_request: Any, start_year: int, end_year: int, output_dir: Path,
    *, repo_root: Path | None = None,
) -> dict[str, Any]:
    """Run each year independently; stop on the first failed year."""
    years = _years(start_year, end_year)
    build_request(natal_request, start_year)
    if output_dir.exists() or output_dir.is_symlink():
        raise ValueError("output directory already exists; will not overwrite it")
    output_dir.mkdir(mode=0o700)
    index: dict[str, Any] = {
        "schema_name": "astrology_career_year_index", "schema_version": "1.0.0",
        "timezone": str(TAIPEI), "start_year": start_year, "end_year": end_year,
        "status": "complete", "years": [],
    }
    for year in years:
        if index["status"] == "blocked":
            index["years"].append({"year": year, "status": "not_run", "reason": "earlier_year_failed"})
            continue
        reason = "annual_summary_failed"
        try:
            report, calculation, handoff = run_summary(natal_request, year, repo_root=repo_root)
            row = _project(year, report, handoff)
            reason = "annual_evidence_write_failed"
            pending = output_dir / f".{year}.tmp"
            pending.mkdir(mode=0o700)
            _write(pending / "calculation.json", calculation)
            if handoff is not None:
                _write(pending / "interpretation_handoff.json", handoff)
            _write(pending / "summary.json", report)
            pending.rename(output_dir / str(year))
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, *_loaded_place_resolution_errors()) as exc:
            index["status"] = "blocked"
            index["years"].append({
                "year": year, "status": "blocked", "reason": reason,
                "error_type": type(exc).__name__,
            })
            continue
        index["years"].append(row)

    with (output_dir / "index.csv").open("x", encoding="utf-8", newline="") as handle:
        table = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        table.writeheader()
        table.writerows(index["years"])
    pending_index = output_dir / "index.json.tmp"
    _write(pending_index, index)
    pending_index.rename(output_dir / "index.json")
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description="Index 2–5 independently verified annual career summaries.")
    parser.add_argument("natal_request", type=Path, help="Standard exact-time Placidus natal request JSON")
    parser.add_argument("--start-year", required=True, type=int)
    parser.add_argument("--end-year", required=True, type=int)
    parser.add_argument("--output-dir", required=True, type=Path, help="New, private output directory")
    args = parser.parse_args()
    try:
        index = run_index(
            json.loads(args.natal_request.read_text(encoding="utf-8")),
            args.start_year, args.end_year, args.output_dir,
        )
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f"Career year index not completed: {type(exc).__name__}.", file=sys.stderr)
        return 1
    print(json.dumps({
        "status": index["status"], "index": str(args.output_dir / "index.json"),
        "csv": str(args.output_dir / "index.csv"),
    }, ensure_ascii=False))
    if index["status"] == "blocked":
        failed = next(row for row in index["years"] if row["status"] == "blocked")
        print(f"Annual career index stopped at {failed['year']}: {failed['error_type']}.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
