"""Build the dependency-free country/timezone projection of the admitted GeoNames data."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from tools.astrology_place_shard_benchmark import (
    EXPECTED_DATASETS,
    GEONAMESCACHE_SOURCE_REVISION,
    GEONAMESCACHE_VERSION,
    load_records,
    locate_data_dir,
    verify_dataset,
)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/astrology/place/v1/COUNTRY_TIMEZONES.json"
SCHEMA = "astrology-country-timezone-index-v1"
PROFILE = 500
COUNTRIES_BYTES = 91860
COUNTRIES_SHA256 = "41c01b0843461207e71ba7530434738a4e7a7c84efd72aba03f547f450ca1ba4"


def build_index() -> bytes:
    data_dir, version = locate_data_dir()
    if version != GEONAMESCACHE_VERSION:
        raise RuntimeError(f"geonamescache version mismatch: {version}")
    cities_path = data_dir / "cities500.json"
    if not verify_dataset(cities_path, PROFILE)["identity_match"]:
        raise RuntimeError("cities500.json source identity mismatch")
    countries_bytes = (data_dir / "countries.json").read_bytes()
    if len(countries_bytes) != COUNTRIES_BYTES or hashlib.sha256(countries_bytes).hexdigest() != COUNTRIES_SHA256:
        raise RuntimeError("countries.json source identity mismatch")

    countries = json.loads(countries_bytes)
    zones = {code: set() for code in countries}
    for city in load_records(cities_path).values():
        code = str(city.get("countrycode", "")).upper()
        zone = str(city.get("timezone", "")).strip()
        if code in zones and zone:
            zones[code].add(zone)

    data = {
        "schema": SCHEMA,
        "profile": PROFILE,
        "source": {
            "package": f"geonamescache=={version}",
            "revision": GEONAMESCACHE_SOURCE_REVISION,
            "cities500_sha256": EXPECTED_DATASETS[PROFILE]["sha256"],
            "countries_sha256": COUNTRIES_SHA256,
            "dataset_origin": "GeoNames",
            "dataset_url": "https://www.geonames.org/",
            "dataset_license": "CC-BY-4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
        },
        "countries": {code: {"name": row["name"], "timezones": sorted(zones[code])}
                      for code, row in countries.items()},
    }
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = build_index()
    print(f"{OUTPUT.name}: bytes={len(data)} sha256={hashlib.sha256(data).hexdigest()}")
    if args.write:
        OUTPUT.write_bytes(data)
    elif not OUTPUT.is_file() or data != OUTPUT.read_bytes():
        print("Country timezone index is missing or stale")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
