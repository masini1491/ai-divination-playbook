#!/usr/bin/env python3
"""End-to-end Astrology Production v1 request orchestrator.

This module is composition infrastructure. It does not add astronomical,
geocoding, interpretation, or Reading Record authority. It normalizes one
bounded request, resolves an admitted city/locality when requested, invokes the
existing natal/transit providers, and re-applies the Astrology runtime gate to
every generated Fact Bundle before returning a portable run artifact.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tools.astrology_extended_ephemeris import (
    OBJECT_IDS as EXTENDED_EPHEMERIS_OBJECT_IDS,
    ExtendedEphemerisError,
    build_extended_object_rows,
)
from tools.astrology_natal_points import POLICIES as NATAL_POINT_POLICIES, build_natal_points
from tools.astrology_runtime import MAJOR_ASPECT_ORBS, gate_bundle
REQUEST_SCHEMA_NAME = "astrology_reading_request"
REQUEST_SCHEMA_VERSION = "1.0.0"
RUN_SCHEMA_NAME = "astrology_reading_run"
RUN_SCHEMA_VERSION = "1.0.0"
ORCHESTRATOR_ID = "astrology-production-orchestrator-v1"
ORCHESTRATOR_VERSION = "1.0.0"
REQUEST_SCHEMA_PATH = "ASTROLOGY_READING_REQUEST_V1.schema.json"
PRODUCTION_MANIFEST_PATH = "admissions/astrology/ASTROLOGY_PRODUCTION_ADMISSION_V1.json"
DEFAULT_HOUSE_SYSTEM = "Placidus"
HOUSE_SYSTEM_SELECTION_DEFAULT = "project_default"
HOUSE_SYSTEM_SELECTION_EXPLICIT = "explicit_user_choice"
ASTRONOMY_PROVIDER_ID = "astronomy-engine-natal-v1"
SWISS_PROVIDER_ID = "swiss-host-natal-v1"
ASTRONOMY_TRANSIT_PROVIDER_ID = "astronomy-engine-transit-v1"
SWISS_TRANSIT_PROVIDER_ID = "pyswisseph-host-transit-v1"
BODY_NAMES = (
    "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter",
    "Saturn", "Uranus", "Neptune", "Pluto", "NorthNode",
)
SUPPORTED_HOUSE_SYSTEMS = {"Whole Sign", "Placidus"}


class OrchestrationInputError(ValueError):
    """A reading request cannot be admitted by the orchestration contract."""

def _select_natal_provider(
    *,
    host_family: str,
    reading_mode: str,
    birth_time_certainty: str,
):
    if host_family == "portable":
        return {
            "selected_provider_id": ASTRONOMY_PROVIDER_ID,
            "preferred_provider_id": None,
            "fallback_used": False,
            "reason_codes": ["PORTABLE_HOST_DEFAULT"],
            "runtime_probe": None,
        }
    if host_family != "chatgpt":
        raise OrchestrationInputError(f"unsupported host_family: {host_family}")
    from tools.astrology_provider_selector import select_natal_provider
    return select_natal_provider(
        host_family=host_family,
        reading_mode=reading_mode,
        birth_time_certainty=birth_time_certainty,
    )


def _select_transit_provider(
    *,
    host_family: str,
    start_utc: str,
    end_utc: str,
):
    if host_family == "portable":
        return {
            "selected_provider_id": ASTRONOMY_TRANSIT_PROVIDER_ID,
            "preferred_provider_id": None,
            "fallback_used": False,
            "reason_codes": ["PORTABLE_TRANSIT_DEFAULT"],
            "runtime_probe": None,
        }
    if host_family != "chatgpt":
        raise OrchestrationInputError(f"unsupported host_family: {host_family}")
    from tools.astrology_provider_selector import select_transit_provider

    return select_transit_provider(
        host_family=host_family,
        start_utc=start_utc,
        end_utc=end_utc,
    )


def _load_astronomy_natal_provider():
    try:
        from tools.astrology_provider import (
            build_natal_bundle,
            build_unknown_time_natal_bundle,
        )
    except ModuleNotFoundError as exc:
        if exc.name == "astronomy":
            raise OrchestrationInputError(
                "portable Astronomy Engine natal runtime unavailable; "
                "resolve ASTROLOGY_MATERIALIZATION.md before classifying Astrology unavailable"
            ) from exc
        raise
    return build_natal_bundle, build_unknown_time_natal_bundle


def _load_swiss_natal_provider():
    from tools import astrology_swiss_provider
    return astrology_swiss_provider


def _load_swiss_transit_provider():
    from tools import astrology_swiss_transit_provider
    return astrology_swiss_transit_provider


def _load_transit_provider():
    try:
        from tools.astrology_transit_provider import build_transit_bundle
    except ModuleNotFoundError as exc:
        if exc.name == "astronomy":
            raise OrchestrationInputError(
                "portable Astronomy Engine transit runtime unavailable; "
                "resolve ASTROLOGY_MATERIALIZATION.md before classifying Astrology unavailable"
            ) from exc
        raise
    return build_transit_bundle


def _load_place_resolver():
    """Load the admitted offline locality resolver only for place input."""
    try:
        from tools.astrology_place_resolver import resolve_place
    except ModuleNotFoundError as exc:
        if exc.name in {"geonamescache", "tools.astrology_place_resolver"}:
            raise OrchestrationInputError(
                "admitted Astrology place resolver runtime unavailable; "
                "provide explicit coordinates + IANA timezone or materialize the resolver separately"
            ) from exc
        raise
    return resolve_place



def _semantic_profile_policy() -> tuple[dict[str, Any], set[str]]:
    path = Path(__file__).resolve().parents[1] / PRODUCTION_MANIFEST_PATH
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise OrchestrationInputError(f"cannot load semantic profile policy: {exc}") from exc
    natal_policy = manifest.get("natal_semantic_policy", {})
    interaction = natal_policy.get("semantic_profile_interaction_profile", {})
    profiles = natal_policy.get("semantic_profiles", {})
    if not isinstance(interaction, dict) or not isinstance(profiles, dict):
        raise OrchestrationInputError("production semantic profile policy is invalid")
    default_profile = interaction.get("default_semantic_profile")
    if not isinstance(default_profile, str) or default_profile not in profiles:
        raise OrchestrationInputError("production semantic profile default is not admitted")
    return interaction, set(profiles)


def _object(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise OrchestrationInputError(f"{path} must be an object")
    return value


def _exact_keys(data: dict[str, Any], *, allowed: set[str], required: set[str], path: str) -> None:
    missing = sorted(required - data.keys())
    if missing:
        raise OrchestrationInputError(f"{path} missing required field(s): {', '.join(missing)}")
    extra = sorted(data.keys() - allowed)
    if extra:
        raise OrchestrationInputError(f"{path} contains unsupported field(s): {', '.join(extra)}")


def _non_empty_string(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise OrchestrationInputError(f"{path} must be a non-empty string")
    return value.strip()


def _finite_number(value: Any, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise OrchestrationInputError(f"{path} must be a number")
    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        raise OrchestrationInputError(f"{path} must be finite")
    return number


def _unique_strings(value: Any, path: str) -> list[str]:
    if not isinstance(value, list) or not value:
        raise OrchestrationInputError(f"{path} must be a non-empty array")
    output: list[str] = []
    for index, item in enumerate(value):
        text = _non_empty_string(item, f"{path}[{index}]")
        if text in output:
            raise OrchestrationInputError(f"{path} must not contain duplicates: {text}")
        output.append(text)
    return output


def _normalize_location(data: Any) -> dict[str, Any]:
    location = _object(data, "$.birth.location")
    _exact_keys(
        location,
        allowed={"place", "coordinates", "country"},
        required=set(),
        path="$.birth.location",
    )
    if set(location) not in ({"place"}, {"coordinates"}, {"country"}):
        raise OrchestrationInputError("$.birth.location must contain exactly one of place, coordinates, or country")

    if "country" in location:
        country = _object(location["country"], "$.birth.location.country")
        _exact_keys(
            country,
            allowed={"name", "country_code"},
            required=set(),
            path="$.birth.location.country",
        )
        if not country:
            raise OrchestrationInputError("$.birth.location.country requires name or country_code")
        normalized_country: dict[str, Any] = {}
        if country.get("name") is not None:
            normalized_country["name"] = _non_empty_string(country["name"], "$.birth.location.country.name")
        if country.get("country_code") is not None:
            code = _non_empty_string(country["country_code"], "$.birth.location.country.country_code").upper()
            if len(code) != 2 or not code.isalpha():
                raise OrchestrationInputError("$.birth.location.country.country_code must be ISO alpha-2")
            normalized_country["country_code"] = code
        return {"country": normalized_country}

    if "place" in location:
        place = _object(location["place"], "$.birth.location.place")
        _exact_keys(
            place,
            allowed={"name", "country_code"},
            required={"name"},
            path="$.birth.location.place",
        )
        normalized: dict[str, Any] = {
            "place": {
                "name": _non_empty_string(place["name"], "$.birth.location.place.name"),
            }
        }
        country_code = place.get("country_code")
        if country_code is not None:
            code = _non_empty_string(country_code, "$.birth.location.place.country_code").upper()
            if len(code) != 2 or not code.isalpha():
                raise OrchestrationInputError("$.birth.location.place.country_code must be ISO alpha-2")
            normalized["place"]["country_code"] = code
        return normalized

    coordinates = _object(location["coordinates"], "$.birth.location.coordinates")
    _exact_keys(
        coordinates,
        allowed={"latitude", "longitude", "timezone_name"},
        required={"latitude", "longitude", "timezone_name"},
        path="$.birth.location.coordinates",
    )
    latitude = _finite_number(coordinates["latitude"], "$.birth.location.coordinates.latitude")
    longitude = _finite_number(coordinates["longitude"], "$.birth.location.coordinates.longitude")
    if not -90.0 <= latitude <= 90.0:
        raise OrchestrationInputError("$.birth.location.coordinates.latitude must be within [-90, 90]")
    if not -180.0 <= longitude <= 180.0:
        raise OrchestrationInputError("$.birth.location.coordinates.longitude must be within [-180, 180]")
    return {
        "coordinates": {
            "latitude": latitude,
            "longitude": longitude,
            "timezone_name": _non_empty_string(
                coordinates["timezone_name"], "$.birth.location.coordinates.timezone_name"
            ),
        }
    }


def _normalize_transit(data: Any) -> dict[str, Any]:
    transit = _object(data, "$.transit")
    _exact_keys(
        transit,
        allowed={
            "start_utc",
            "end_utc",
            "moving_bodies",
            "natal_targets",
            "aspects",
            "include_transit_to_natal",
            "include_stations",
            "include_ingresses",
            "include_house_ingresses",
            "include_house_context",
            "house_context_utc",
        },
        required={"start_utc", "end_utc", "moving_bodies"},
        path="$.transit",
    )
    moving_bodies = _unique_strings(transit["moving_bodies"], "$.transit.moving_bodies")
    for body in moving_bodies:
        if body not in BODY_NAMES or body == "NorthNode":
            raise OrchestrationInputError(f"$.transit.moving_bodies contains unsupported body: {body}")
    include_transit_to_natal = transit.get("include_transit_to_natal", True)
    if not isinstance(include_transit_to_natal, bool):
        raise OrchestrationInputError("$.transit.include_transit_to_natal must be boolean")
    natal_targets = _unique_strings(transit["natal_targets"], "$.transit.natal_targets") if "natal_targets" in transit else []
    for target in natal_targets:
        if target not in BODY_NAMES:
            raise OrchestrationInputError(f"$.transit.natal_targets contains unsupported target: {target}")
    aspects = _unique_strings(transit["aspects"], "$.transit.aspects") if "aspects" in transit else []
    for aspect in aspects:
        if aspect not in MAJOR_ASPECT_ORBS:
            raise OrchestrationInputError(f"$.transit.aspects contains unsupported aspect: {aspect}")
    if include_transit_to_natal and not natal_targets:
        raise OrchestrationInputError("$.transit.natal_targets is required when include_transit_to_natal=true")
    if include_transit_to_natal and not aspects:
        raise OrchestrationInputError("$.transit.aspects is required when include_transit_to_natal=true")

    include_stations = transit.get("include_stations", True)
    include_ingresses = transit.get("include_ingresses", True)
    include_house_ingresses = transit.get("include_house_ingresses", False)
    include_house_context = transit.get("include_house_context", False)
    if not isinstance(include_stations, bool):
        raise OrchestrationInputError("$.transit.include_stations must be boolean")
    if not isinstance(include_ingresses, bool):
        raise OrchestrationInputError("$.transit.include_ingresses must be boolean")
    if not isinstance(include_house_ingresses, bool):
        raise OrchestrationInputError("$.transit.include_house_ingresses must be boolean")
    if not isinstance(include_house_context, bool):
        raise OrchestrationInputError("$.transit.include_house_context must be boolean")
    house_context_utc = transit.get("house_context_utc")
    if include_house_context and house_context_utc is None:
        raise OrchestrationInputError("$.transit.house_context_utc is required when include_house_context=true")
    if house_context_utc is not None:
        house_context_utc = _non_empty_string(house_context_utc, "$.transit.house_context_utc")
    if not any((include_transit_to_natal, include_stations, include_ingresses, include_house_ingresses, include_house_context)):
        raise OrchestrationInputError("$.transit must enable at least one event family")

    return {
        "start_utc": _non_empty_string(transit["start_utc"], "$.transit.start_utc"),
        "end_utc": _non_empty_string(transit["end_utc"], "$.transit.end_utc"),
        "moving_bodies": moving_bodies,
        "natal_targets": natal_targets,
        "aspects": aspects,
        "include_transit_to_natal": include_transit_to_natal,
        "include_stations": include_stations,
        "include_ingresses": include_ingresses,
        "include_house_ingresses": include_house_ingresses,
        "include_house_context": include_house_context,
        "house_context_utc": house_context_utc,
    }


def normalize_request(data: Any) -> dict[str, Any]:
    root = _object(data, "$")
    _exact_keys(
        root,
        allowed={"schema_name", "schema_version", "reading_mode", "subject_ref", "birth", "transit", "extended_objects", "natal_points", "semantic_profile"},
        required={"schema_name", "schema_version", "reading_mode", "subject_ref", "birth"},
        path="$",
    )
    if root["schema_name"] != REQUEST_SCHEMA_NAME:
        raise OrchestrationInputError(f"$.schema_name must equal {REQUEST_SCHEMA_NAME}")
    if root["schema_version"] != REQUEST_SCHEMA_VERSION:
        raise OrchestrationInputError(f"$.schema_version must equal {REQUEST_SCHEMA_VERSION}")

    reading_mode = _non_empty_string(root["reading_mode"], "$.reading_mode")
    if reading_mode not in {"natal", "transit"}:
        raise OrchestrationInputError("$.reading_mode must be natal or transit")
    if reading_mode == "natal" and "transit" in root:
        raise OrchestrationInputError("$.transit is only allowed when reading_mode=transit")
    if reading_mode == "transit" and "transit" not in root:
        raise OrchestrationInputError("$.transit is required when reading_mode=transit")

    semantic_profile: str | None = None
    semantic_profile_selection: str | None = None
    raw_semantic_profile = root.get("semantic_profile")
    if reading_mode == "natal":
        profile_policy, admitted_profiles = _semantic_profile_policy()
        if raw_semantic_profile is None:
            semantic_profile = profile_policy["default_semantic_profile"]
            semantic_profile_selection = profile_policy["default_selection_value"]
        else:
            semantic_profile = _non_empty_string(raw_semantic_profile, "$.semantic_profile")
            if semantic_profile not in admitted_profiles:
                raise OrchestrationInputError(
                    f"$.semantic_profile is not production-admitted: {semantic_profile}"
                )
            semantic_profile_selection = profile_policy["explicit_selection_value"]
    elif raw_semantic_profile is not None:
        raise OrchestrationInputError("$.semantic_profile is admitted only when reading_mode=natal")

    birth = _object(root["birth"], "$.birth")
    _exact_keys(
        birth,
        allowed={"local_datetime", "local_date", "birth_time_certainty", "house_system", "location"},
        required={"birth_time_certainty", "location"},
        path="$.birth",
    )
    certainty = _non_empty_string(birth["birth_time_certainty"], "$.birth.birth_time_certainty")
    if certainty not in {"exact", "approximate", "unknown"}:
        raise OrchestrationInputError("$.birth.birth_time_certainty must be exact, approximate, or unknown")

    normalized_birth: dict[str, Any] = {
        "birth_time_certainty": certainty,
        "location": _normalize_location(birth["location"]),
    }
    if certainty == "unknown":
        if reading_mode != "natal":
            raise OrchestrationInputError("unknown birth time is admitted only for natal invariant-only readings")
        if "local_date" not in birth:
            raise OrchestrationInputError("$.birth.local_date is required when birth_time_certainty=unknown")
        if "local_datetime" in birth:
            raise OrchestrationInputError("$.birth.local_datetime must not be supplied when birth_time_certainty=unknown")
        if birth.get("house_system") not in (None,):
            raise OrchestrationInputError("$.birth.house_system must be null or omitted when birth_time_certainty=unknown")
        normalized_birth["local_date"] = _non_empty_string(birth["local_date"], "$.birth.local_date")
        normalized_birth["house_system"] = None
    else:
        if "local_datetime" not in birth:
            raise OrchestrationInputError("$.birth.local_datetime is required for exact/approximate birth time")
        if "local_date" in birth:
            raise OrchestrationInputError("$.birth.local_date is only allowed when birth_time_certainty=unknown")
        raw_house_system = birth.get("house_system")
        if raw_house_system is None:
            house_system = DEFAULT_HOUSE_SYSTEM
            house_system_selection = HOUSE_SYSTEM_SELECTION_DEFAULT
        else:
            house_system = _non_empty_string(raw_house_system, "$.birth.house_system")
            if house_system not in SUPPORTED_HOUSE_SYSTEMS:
                raise OrchestrationInputError(
                    f"$.birth.house_system must be one of {sorted(SUPPORTED_HOUSE_SYSTEMS)}"
                )
            house_system_selection = HOUSE_SYSTEM_SELECTION_EXPLICIT
        if "country" in normalized_birth["location"]:
            raise OrchestrationInputError(
                "$.birth.location.country is admitted only for unknown-time invariant-only natal readings"
            )
        normalized_birth["local_datetime"] = _non_empty_string(
            birth["local_datetime"], "$.birth.local_datetime"
        )
        normalized_birth["house_system"] = house_system
        normalized_birth["house_system_selection"] = house_system_selection

    normalized: dict[str, Any] = {
        "schema_name": REQUEST_SCHEMA_NAME,
        "schema_version": REQUEST_SCHEMA_VERSION,
        "reading_mode": reading_mode,
        "subject_ref": _non_empty_string(root["subject_ref"], "$.subject_ref"),
        "birth": normalized_birth,
    }
    if semantic_profile is not None and semantic_profile_selection is not None:
        normalized["semantic_profile"] = semantic_profile
        normalized["semantic_profile_selection"] = semantic_profile_selection
    if "extended_objects" in root:
        extended_objects = _unique_strings(root["extended_objects"], "$.extended_objects")
        unsupported = [object_id for object_id in extended_objects if object_id not in EXTENDED_EPHEMERIS_OBJECT_IDS]
        if unsupported:
            raise OrchestrationInputError(f"$.extended_objects contains unsupported object(s): {unsupported}")
        if reading_mode != "natal":
            raise OrchestrationInputError("$.extended_objects is admitted only when reading_mode=natal")
        if certainty == "unknown":
            raise OrchestrationInputError("$.extended_objects requires exact or approximate birth time")
        normalized["extended_objects"] = extended_objects
    if "natal_points" in root:
        points = _unique_strings(root["natal_points"], "$.natal_points")
        if not points or any(point not in NATAL_POINT_POLICIES for point in points):
            raise OrchestrationInputError("$.natal_points contains unsupported object(s)")
        if reading_mode != "natal" or certainty not in ("exact", "approximate"):
            raise OrchestrationInputError("$.natal_points requires an exact or approximate natal birth time")
        normalized["natal_points"] = points
    if reading_mode == "transit":
        normalized["transit"] = _normalize_transit(root["transit"])
        if normalized["transit"]["include_house_ingresses"] and certainty != "exact":
            raise OrchestrationInputError("transit house ingress search requires birth_time_certainty=exact")
        if normalized["transit"]["include_house_context"] and certainty != "exact":
            raise OrchestrationInputError("transit house context requires birth_time_certainty=exact")
    return normalized


def _resolve_location(normalized: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    location = normalized["birth"]["location"]
    if "country" in location:
        from tools.astrology_country_timezone import CountryTimezoneError, resolve_country_timezone

        country = location["country"]
        try:
            result = resolve_country_timezone(country.get("name"), country_code=country.get("country_code"))
        except CountryTimezoneError as exc:
            raise OrchestrationInputError(str(exc)) from exc
        resolved = result["resolved"]
        return (
            {"timezone_name": resolved["timezone_name"]},
            {"resolution_mode": "offline_country_timezone_resolver", **result},
        )

    if "place" in location:
        resolve_place = _load_place_resolver()
        place = location["place"]
        result = resolve_place(place["name"], country_code=place.get("country_code"))
        resolved = result["resolved"]
        return (
            {
                "latitude": resolved["latitude"],
                "longitude": resolved["longitude"],
                "timezone_name": resolved["timezone_name"],
            },
            {
                "resolution_mode": "offline_place_resolver",
                **result,
            },
        )

    coordinates = location["coordinates"]
    return (
        {
            "latitude": coordinates["latitude"],
            "longitude": coordinates["longitude"],
            "timezone_name": coordinates["timezone_name"],
        },
        {
            "resolution_mode": "explicit_coordinates",
            "resolved": dict(coordinates),
        },
    )


def _admit_bundle(bundle: dict[str, Any], stage: str) -> dict[str, Any]:
    gate = gate_bundle(bundle)
    if not gate["interpretation_allowed"]:
        raise RuntimeError(f"{stage} bundle rejected by Astrology runtime gate: {gate['errors']}")
    return gate


def _engine_provenance(
    natal_bundle: dict[str, Any],
    transit_bundle: dict[str, Any] | None,
    input_resolution: dict[str, Any],
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "orchestrator_id": ORCHESTRATOR_ID,
        "orchestrator_version": ORCHESTRATOR_VERSION,
        "request_schema": f"{REQUEST_SCHEMA_NAME}@{REQUEST_SCHEMA_VERSION}",
        "natal_provider_id": natal_bundle.get("provider", {}).get("provider_id"),
        "natal_provider_version": natal_bundle.get("provider", {}).get("provider_version"),
        "runtime_gate": "tools/astrology_runtime.py",
        "location_resolution_mode": input_resolution.get("resolution_mode"),
    }
    extended_provider = natal_bundle.get("provider", {}).get("extended_ephemeris")
    if isinstance(extended_provider, dict):
        result["extended_ephemeris_provider_id"] = extended_provider.get("provider_id")
        result["extended_ephemeris_provider_version"] = extended_provider.get("provider_version")
        result["extended_ephemeris_data_commit"] = extended_provider.get("exact_data_commit")
    if input_resolution.get("resolver"):
        result["place_resolver_id"] = input_resolution["resolver"].get("resolver_id")
        result["place_resolver_version"] = input_resolution["resolver"].get("resolver_version")
    if transit_bundle is not None:
        result["transit_provider_id"] = transit_bundle.get("provider", {}).get("provider_id")
        result["transit_provider_version"] = transit_bundle.get("provider", {}).get("provider_version")
    return result


def run_request(
    data: Any, *, host_family: str = "portable"
) -> dict[str, Any]:
    normalized = normalize_request(data)
    resolved, input_resolution = _resolve_location(normalized)
    birth = normalized["birth"]
    is_transit = normalized["reading_mode"] == "transit"

    transit_selection: dict[str, Any] | None = None
    if is_transit:
        transit = normalized["transit"]
        transit_selection = _select_transit_provider(
            host_family=host_family,
            start_utc=transit["start_utc"],
            end_utc=transit["end_utc"],
        )
        if transit_selection["selected_provider_id"] == SWISS_TRANSIT_PROVIDER_ID:
            provider_selection = _select_natal_provider(
                host_family=host_family,
                reading_mode="natal",
                birth_time_certainty=birth["birth_time_certainty"],
            )
            if provider_selection["selected_provider_id"] != SWISS_PROVIDER_ID:
                transit_selection = {
                    **transit_selection,
                    "selected_provider_id": ASTRONOMY_TRANSIT_PROVIDER_ID,
                    "fallback_used": True,
                    "reason_codes": transit_selection.get("reason_codes", [])
                    + ["PAIRED_SWISS_NATAL_PROVIDER_UNAVAILABLE"],
                }
                provider_selection = {
                    "selected_provider_id": ASTRONOMY_PROVIDER_ID,
                    "preferred_provider_id": SWISS_PROVIDER_ID,
                    "fallback_used": True,
                    "reason_codes": ["TRANSIT_PAIR_FALLBACK_TO_PORTABLE"],
                    "runtime_probe": provider_selection.get("runtime_probe"),
                }
        else:
            provider_selection = {
                "selected_provider_id": ASTRONOMY_PROVIDER_ID,
                "preferred_provider_id": None,
                "fallback_used": False,
                "reason_codes": ["TRANSIT_PAIRED_PORTABLE_NATAL"],
                "runtime_probe": transit_selection.get("runtime_probe"),
            }
    else:
        provider_selection = _select_natal_provider(
            host_family=host_family,
            reading_mode="natal",
            birth_time_certainty=birth["birth_time_certainty"],
        )

    def build_astronomy_natal() -> dict[str, Any]:
        if birth["birth_time_certainty"] == "unknown":
            _, build_unknown_time_natal_bundle = _load_astronomy_natal_provider()
            return build_unknown_time_natal_bundle(
                local_date=birth["local_date"],
                timezone_name=resolved["timezone_name"],
                subject_ref=normalized["subject_ref"],
            )
        build_natal_bundle, _ = _load_astronomy_natal_provider()
        return build_natal_bundle(
            local_datetime=birth["local_datetime"],
            timezone_name=resolved["timezone_name"],
            latitude=resolved["latitude"],
            longitude=resolved["longitude"],
            house_system=birth["house_system"],
            subject_ref=normalized["subject_ref"],
            birth_time_certainty=birth["birth_time_certainty"],
        )

    def build_swiss_natal() -> dict[str, Any]:
        swiss_provider = _load_swiss_natal_provider()
        return swiss_provider.build_natal_bundle(
            local_datetime=birth["local_datetime"],
            timezone_name=resolved["timezone_name"],
            latitude=resolved["latitude"],
            longitude=resolved["longitude"],
            house_system=birth["house_system"],
            subject_ref=normalized["subject_ref"],
            birth_time_certainty=birth["birth_time_certainty"],
        )

    if provider_selection["selected_provider_id"] == SWISS_PROVIDER_ID:
        swiss_provider = _load_swiss_natal_provider()
        try:
            natal_bundle = build_swiss_natal()
        except swiss_provider.SwissProviderUnavailable:
            natal_bundle = build_astronomy_natal()
            provider_selection = {
                **provider_selection,
                "selected_provider_id": ASTRONOMY_PROVIDER_ID,
                "fallback_used": True,
                "reason_codes": provider_selection.get("reason_codes", [])
                + ["SWISS_RUNTIME_LOST_AFTER_PROBE"],
            }
            if transit_selection is not None:
                transit_selection = {
                    **transit_selection,
                    "selected_provider_id": ASTRONOMY_TRANSIT_PROVIDER_ID,
                    "fallback_used": True,
                    "reason_codes": transit_selection.get("reason_codes", [])
                    + ["PAIRED_SWISS_RUNTIME_LOST_AFTER_PROBE"],
                }
    else:
        natal_bundle = build_astronomy_natal()

    if normalized.get("extended_objects"):
        extended_rows, extended_provider = build_extended_object_rows(
            normalized["extended_objects"],
            natal_bundle["provider"]["resolved_utc_iso"],
            house_facts=natal_bundle["facts"]["houses"],
        )
        natal_bundle["facts"]["objects"].extend(extended_rows)
        natal_bundle["provider"]["extended_ephemeris"] = extended_provider
    if normalized.get("natal_points"):
        point_rows, point_provenance = build_natal_points(
            normalized["natal_points"], natal_bundle["provider"], natal_bundle["facts"]["houses"],
        )
        natal_bundle["facts"]["objects"].extend(point_rows)
        natal_bundle["provider"]["natal_points"] = point_provenance
    natal_gate = _admit_bundle(natal_bundle, "natal")

    transit_bundle: dict[str, Any] | None = None
    transit_gate: dict[str, Any] | None = None
    if is_transit:
        transit = normalized["transit"]
        assert transit_selection is not None
        transit_kwargs = dict(
            start_utc=transit["start_utc"],
            end_utc=transit["end_utc"],
            subject_ref=normalized["subject_ref"],
            moving_bodies=transit["moving_bodies"],
            natal_targets=transit["natal_targets"],
            aspects=transit["aspects"],
            include_transit_to_natal=transit["include_transit_to_natal"],
            include_stations=transit["include_stations"],
            include_ingresses=transit["include_ingresses"],
            include_house_ingresses=transit["include_house_ingresses"],
            include_house_context=transit["include_house_context"],
            house_context_utc=transit["house_context_utc"],
        )

        if transit_selection["selected_provider_id"] == SWISS_TRANSIT_PROVIDER_ID:
            swiss_transit = _load_swiss_transit_provider()
            try:
                transit_bundle = swiss_transit.build_transit_bundle(
                    natal_bundle,
                    **transit_kwargs,
                )
            except swiss_transit.SwissTransitProviderUnavailable:
                # Pair-atomic fallback: recompute the natal baseline with Astronomy
                # before running the portable transit provider.
                natal_bundle = build_astronomy_natal()
                natal_gate = _admit_bundle(natal_bundle, "natal")
                transit_selection = {
                    **transit_selection,
                    "selected_provider_id": ASTRONOMY_TRANSIT_PROVIDER_ID,
                    "fallback_used": True,
                    "reason_codes": transit_selection.get("reason_codes", [])
                    + ["SWISS_TRANSIT_RUNTIME_LOST_AFTER_PROBE"],
                }
                build_transit_bundle = _load_transit_provider()
                transit_bundle = build_transit_bundle(natal_bundle, **transit_kwargs)
        else:
            build_transit_bundle = _load_transit_provider()
            transit_bundle = build_transit_bundle(natal_bundle, **transit_kwargs)

        transit_gate = _admit_bundle(transit_bundle, "transit")

    bundles: dict[str, Any] = {"natal": natal_bundle}
    gates: dict[str, Any] = {"natal": natal_gate}
    if transit_bundle is not None and transit_gate is not None:
        bundles["transit"] = transit_bundle
        gates["transit"] = transit_gate

    return {
        "schema_name": RUN_SCHEMA_NAME,
        "schema_version": RUN_SCHEMA_VERSION,
        "status": "admitted",
        "interpretation_allowed": all(gate["interpretation_allowed"] for gate in gates.values()),
        "orchestrator": {
            "orchestrator_id": ORCHESTRATOR_ID,
            "orchestrator_version": ORCHESTRATOR_VERSION,
            "request_schema_path": REQUEST_SCHEMA_PATH,
            "authority": "composition_only",
        },
        "normalized_request": normalized,
        "input_resolution": input_resolution,
        "fact_bundles": bundles,
        "runtime_gates": gates,
        "reading_record_bridge": {
            "target_owner": "READING_RECORD.md",
            "target_record_schema_version": "2",
            "complete_reading_record": False,
            "storage_policy": "external_only",
            "layer_1_method_input": normalized,
            "layer_2b_structured_method_fact": bundles,
            "engine_provenance": _engine_provenance(
                natal_bundle,
                transit_bundle,
                input_resolution,
            ),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run one normalized Astrology Production v1 natal/transit request end to end."
    )
    parser.add_argument("request", type=Path, help="Path to astrology_reading_request@1.0.0 JSON")
    parser.add_argument(
        "--host-family",
        choices=["chatgpt", "portable"],
        default="portable",
        help="ChatGPT may use only a preinstalled host-native Swiss runtime.",
    )
    args = parser.parse_args()
    try:
        data = json.loads(args.request.read_text(encoding="utf-8"))
        result = run_request(data, host_family=args.host_family)
    except (
        OSError,
        json.JSONDecodeError,
        OrchestrationInputError,
        ExtendedEphemerisError,
        RuntimeError,
    ) as exc:
        result = {
            "schema_name": RUN_SCHEMA_NAME,
            "schema_version": RUN_SCHEMA_VERSION,
            "status": "rejected",
            "interpretation_allowed": False,
            "error": str(exc),
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1
    except Exception as exc:
        # Preserve the admitted resolver's public PlaceResolutionError for direct
        # callers without importing geonamescache on coordinates-only cold start.
        if not (
            exc.__class__.__module__ == "tools.astrology_place_resolver"
            and exc.__class__.__name__ == "PlaceResolutionError"
        ):
            raise
        result = {
            "schema_name": RUN_SCHEMA_NAME,
            "schema_version": RUN_SCHEMA_VERSION,
            "status": "rejected",
            "interpretation_allowed": False,
            "error": str(exc),
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
