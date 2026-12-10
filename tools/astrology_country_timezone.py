"""Resolve only country-level IANA timezones from the admitted offline projection."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ADMISSION_PATH = ROOT / "admissions/astrology/ASTROLOGY_PLACE_RESOLVER_ADMISSION_V1.json"
INDEX_RELATIVE_PATH = "data/astrology/place/v1/COUNTRY_TIMEZONES.json"
INDEX_PATH = ROOT / INDEX_RELATIVE_PATH
SCHEMA = "astrology-country-timezone-index-v1"
PROFILE = 500


class CountryTimezoneError(ValueError):
    """Country identity or unique timezone could not be established."""


def _verified_index() -> tuple[dict[str, Any], dict[str, Any], str]:
    try:
        admission = json.loads(ADMISSION_PATH.read_bytes())
        config = admission["country_timezone_projection"]
        if (
            config["status"] != "PRODUCTION_ADMITTED_PROFILE_500_ONLY"
            or config["schema"] != SCHEMA
            or config["profile"] != PROFILE
            or config["path"] != INDEX_RELATIVE_PATH
        ):
            raise ValueError("country timezone projection is not admitted")
        data = INDEX_PATH.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if len(data) != config["byte_size"] or digest != config["sha256"]:
            raise ValueError("country timezone index size or SHA-256 mismatch")
        index = json.loads(data)
        if (
            index["schema"] != SCHEMA
            or index["profile"] != PROFILE
            or index["source"]["revision"] != admission["dependency"]["source_revision"]
            or index["source"]["package"] != f'{admission["dependency"]["package"]}=={admission["dependency"]["version"]}'
            or index["source"]["cities500_sha256"] != config["cities500_sha256"]
            or index["source"]["countries_sha256"] != config["countries_sha256"]
            or not isinstance(index["countries"], dict)
        ):
            raise ValueError("country timezone index identity mismatch")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CountryTimezoneError(
            f"verified Astrology country timezone index unavailable: {exc}"
        ) from exc
    return admission, index, digest


def resolve_country_timezone(
    name: str | None = None, *, country_code: str | None = None,
) -> dict[str, Any]:
    if not name and not country_code:
        raise CountryTimezoneError("country name or country_code is required")
    admission, index, digest = _verified_index()
    normalized_code = country_code.upper() if country_code else None
    normalized_name = name.strip().casefold() if name else None
    matches = [
        (code, row) for code, row in index["countries"].items()
        if (not normalized_code or code == normalized_code)
        and (not normalized_name or row["name"].casefold() == normalized_name)
    ]
    if not matches:
        raise CountryTimezoneError("country not found in offline GeoNames country dataset")
    if len(matches) != 1:
        raise CountryTimezoneError("country identity is ambiguous; provide ISO alpha-2 country_code")
    code, row = matches[0]
    zones = row["timezones"]
    if len(zones) != 1:
        raise CountryTimezoneError(
            "country does not resolve to one unique IANA timezone in the admitted offline dataset; "
            f"country_code={code} timezone_count={len(zones)} timezones={zones[:10]}"
        )

    source = index["source"]
    return {
        "resolver": {
            "resolver_id": admission["resolver_id"],
            "resolver_version": admission["resolver_version"],
            "package": source["package"],
            "source_revision": source["revision"],
            "dataset_origin": source["dataset_origin"],
            "dataset_license": source["dataset_license"],
            "transport": SCHEMA,
            "profile": PROFILE,
            "index_sha256": digest,
            "cities500_sha256": source["cities500_sha256"],
            "countries_sha256": source["countries_sha256"],
        },
        "query": {"name": name, "country_code": country_code},
        "resolved": {"name": row["name"], "country_code": code, "timezone_name": zones[0]},
    }
