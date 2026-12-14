#!/usr/bin/env python3
"""Index two to five independent Taipei civil-year relationship summaries.

This is a projection of the existing bounded annual route, not a new
interpretation, cross-year window search, or relationship prediction.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
from typing import Any

from tools.astrology_annual_relationship_summary import SCHEMA, build_request, run_summary
from tools.astrology_annual_timeline import TAIPEI, _year_bounds
from tools.astrology_reading_pipeline import _loaded_place_resolution_errors

FIELDS = (
    "year", "status", "reason", "crossing_count", "start_taipei", "end_taipei",
    "summary", "calculation", "interpretation_handoff", "error_type",
)


def _years(start_year: int, end_year: int) -> range:
    _year_bounds(start_year)
    _year_bounds(end_year)
    if not 2 <= end_year - start_year + 1 <= 5:
        raise ValueError("specify a contiguous range of two to five years")
    return range(start_year, end_year + 1)


def _project(year: int, report: dict[str, Any], handoff: dict[str, Any] | None) -> dict[str, Any]:
    if (report["schema_name"], report["year"]) != (SCHEMA, year):
        raise ValueError("unexpected annual summary identity")
    status, reason, rows = report["status"], report["reflection_status"], report["crossings"]
    entry: dict[str, Any] = {
        "year": year, "status": status, "reason": reason, "crossing_count": len(rows),
        "summary": f"{year}/summary.json", "calculation": f"{year}/calculation.json",
    }
    if handoff is not None:
        entry["interpretation_handoff"] = f"{year}/interpretation_handoff.json"
    if status == "reflected":
        if reason != "admitted" or len(rows) != 2 or handoff is None:
            raise ValueError("incomplete admitted annual reflection")
        entry.update(
            start_taipei=rows[0]["taipei_time"], end_taipei=rows[1]["taipei_time"],
            fact_ids=[row["fact_id"] for row in rows],
        )
    elif status != "facts_only" or report["guarded_output"] is not None:
        raise ValueError("unexpected annual output status")
    return entry


def _write(path: Path, value: dict[str, Any]) -> None:
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def run_index(
    natal_request: Any, start_year: int, end_year: int, output_dir: Path,
    *, repo_root: Path | None = None,
) -> dict[str, Any]:
    """Write independent annual outputs; stop on the first failed year."""
    years = _years(start_year, end_year)
    build_request(natal_request, start_year)
    if output_dir.exists() or output_dir.is_symlink():
        raise ValueError("output directory already exists; will not overwrite it")
    output_dir.mkdir(mode=0o700)
    index: dict[str, Any] = {
        "schema_name": "astrology_relationship_year_index", "schema_version": "1.0.0",
        "timezone": str(TAIPEI), "start_year": start_year, "end_year": end_year,
        "status": "complete", "years": [],
    }
    for year in years:
        if index["status"] == "blocked":
            index["years"].append({"year": year, "status": "not_run", "reason": "earlier_year_failed"})
            continue
        try:
            report, calculation, handoff = run_summary(natal_request, year, repo_root=repo_root)
            row = _project(year, report, handoff)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, *_loaded_place_resolution_errors()) as exc:
            index["status"] = "blocked"
            index["years"].append({
                "year": year, "status": "blocked", "reason": "annual_summary_failed",
                "error_type": type(exc).__name__,
            })
            continue
        directory = output_dir / str(year)
        directory.mkdir(mode=0o700)
        _write(directory / "calculation.json", calculation)
        if handoff is not None:
            _write(directory / "interpretation_handoff.json", handoff)
        _write(directory / "summary.json", report)
        index["years"].append(row)

    with (output_dir / "index.csv").open("x", encoding="utf-8", newline="") as handle:
        table = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        table.writeheader()
        table.writerows(index["years"])
    # Write the completion marker only after all referenced files exist.
    pending = output_dir / "index.json.tmp"
    _write(pending, index)
    pending.rename(output_dir / "index.json")
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description="Index 2–5 independently verified annual relationship summaries.")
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
        print(f"Relationship year index not completed: {type(exc).__name__}.", file=sys.stderr)
        return 1
    print(json.dumps({
        "status": index["status"], "index": str(args.output_dir / "index.json"),
        "csv": str(args.output_dir / "index.csv"),
    }, ensure_ascii=False))
    if index["status"] == "blocked":
        failed = next(row for row in index["years"] if row["status"] == "blocked")
        print(f"Annual relationship summary stopped at {failed['year']}: {failed['error_type']}.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
