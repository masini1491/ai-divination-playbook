"""Explicit project-owned natal geometry. No aspect or interpretation authority."""
from __future__ import annotations

from datetime import datetime, timezone
import math

POLICIES = {
    "Vertex": "vertex-prime-vertical-ecliptic-v1",
    "MeanBlackMoonLilith": "black-moon-lilith-mean-iers2003-v1",
}


class NatalPointError(RuntimeError):
    """An explicitly requested natal point could not be established."""


def _finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def vertex_longitude(armc_deg: float, obliquity_deg: float, latitude_deg: float) -> float:
    """West intersection; promote the bounded AST-P1-040 geometry, not an alias."""
    if not all(_finite(x) for x in (armc_deg, obliquity_deg, latitude_deg)):
        raise NatalPointError("Vertex geometry requires finite inputs")
    if not -90 < latitude_deg < 90:
        raise NatalPointError("Vertex is undefined at geographic poles")
    theta, eps, phi = map(math.radians, (armc_deg % 360, obliquity_deg, latitude_deg))
    # Cross product of local north and the ecliptic north pole (equatorial frame).
    nx, ny, nz = -math.sin(phi) * math.cos(theta), -math.sin(phi) * math.sin(theta), math.cos(phi)
    c, s = math.cos(eps), math.sin(eps)
    x, y, z = ny*c + nz*s, -nx*c, -nx*s
    length = math.hypot(x, y, z)
    if length <= 1e-14:
        raise NatalPointError("Vertex great-circle intersection is degenerate")
    east = (-math.sin(theta)*x + math.cos(theta)*y) / length
    if abs(east) <= 1e-12:
        raise NatalPointError("Vertex west/east branch is undefined")
    orientation = -1 if east > 0 else 1
    return math.degrees(math.atan2(orientation*(c*y + s*z), orientation*x)) % 360


def mean_black_moon_lilith_longitude(tt_centuries: float) -> float:
    """AST-P1-020: IERS 2003 mean lunar apogee, mean ecliptic/equinox of date."""
    if not _finite(tt_centuries) or not -2 <= tt_centuries <= 2:
        raise NatalPointError("Mean Black Moon Lilith date outside verified IERS window")
    t = tt_centuries
    # IERS fundamental arguments in arcseconds: l, F, and mean ascending node.
    l = 485868.249036 + t*(1717915923.2178 + t*(31.8792 + t*(0.051635 - t*0.00024470)))
    f = 335779.526232 + t*(1739527262.8478 + t*(-12.7512 + t*(-0.001037 + t*0.00000417)))
    omega = 450160.398036 + t*(-6962890.5431 + t*(7.4722 + t*(0.007702 - t*0.00005939)))
    turn = 1_296_000.0
    return ((f % turn) + (omega % turn) - (l % turn) + turn/2) % turn / 3600.0


def house_for(longitude: float, houses: list) -> int:
    if len(houses) != 12:
        raise NatalPointError("Natal points require twelve admitted house cusps")
    cusps = [None]*12
    for row in houses:
        h, cusp = row["house_number"], row["cusp_longitude_deg"]
        if type(h) is not int or not 1 <= h <= 12 or not _finite(cusp) or not 0 <= cusp < 360 or cusps[h-1] is not None:
            raise NatalPointError("Natal point house cusps are invalid")
        cusps[h-1] = cusp
    widths = [(cusps[(i+1)%12] - x) % 360 for i, x in enumerate(cusps)]
    if min(widths) <= 0 or not math.isclose(sum(widths), 360, abs_tol=1e-8):
        raise NatalPointError("Natal point house cusps must cover one circle")
    for i, cusp in enumerate(cusps):
        if (longitude-cusp) % 360 < widths[i]:
            return i+1
    raise NatalPointError("Natal point house placement is undefined")


def _row(point: str, longitude: float, houses: list) -> dict:
    sign = int(longitude // 30)
    return {"fact_id": f"fact:object:{point.lower()}", "object_type": "point",
            "object_id": point, "longitude_deg": longitude, "sign_index": sign,
            "sign_degree": longitude - 30*sign, "house_number": house_for(longitude, houses),
            "derivation_policy": POLICIES[point]}


def build_natal_points(requested: list[str], provider: dict, houses: list) -> tuple[list[dict], dict]:
    """Use the same resolved instant/location as the base approved natal provider."""
    try:
        import astronomy
        from tools.astrology_provider import _astronomy_time, _local_sidereal_hours, _mean_obliquity_deg
    except ImportError as exc:
        raise NatalPointError("Verified Astrology geometry dependency is unavailable") from exc
    when = datetime.fromisoformat(provider["resolved_utc_iso"])
    if when.tzinfo is None:
        raise NatalPointError("Natal points require a resolved UTC birth instant")
    t = _astronomy_time(when.astimezone(timezone.utc))
    lat, lon = provider["latitude"], provider["longitude"]
    if not _finite(lat) or not _finite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise NatalPointError("Natal points require valid resolved coordinates")
    rows = []
    for point in requested:
        if point == "Vertex":
            value = vertex_longitude(_local_sidereal_hours(t, lon)*15, _mean_obliquity_deg(t), lat)
        elif point == "MeanBlackMoonLilith":
            value = mean_black_moon_lilith_longitude(t.tt/36525.0)
        else:
            raise NatalPointError("Unsupported natal point")
        rows.append(_row(point, value, houses))
    return rows, {"requested_object_ids": requested,
                  "policies": {point: POLICIES[point] for point in requested}}


def validate_natal_points(data: dict, objects: list, houses: list) -> list[dict]:
    """Validate provenance, placement and closed scope without re-running astronomy."""
    rows = [(i, row) for i, row in enumerate(objects) if isinstance(row, dict)
            and isinstance(row.get("object_id"), str) and row["object_id"] in POLICIES]
    provider = data.get("provider")
    config = provider.get("natal_points") if isinstance(provider, dict) else None
    err = []
    def reject(code, path, message):
        err.append({"code": code, "path": path, "message": message})
    if not rows:
        if isinstance(provider, dict) and "natal_points" in provider:
            reject("NATAL_POINT_NO_FACTS", "$.provider.natal_points", "point provenance requires point rows")
        return err
    if (data.get("reading_mode") != "natal" or data.get("birth_time_certainty") not in ("exact", "approximate")
            or data.get("fact_source") != "approved_provider"):
        reject("NATAL_POINT_SCOPE", "$.facts.objects", "points require approved known-time natal facts")
    ids = [row["object_id"] for _, row in rows]
    expected = {"requested_object_ids": ids, "policies": {point: POLICIES[point] for point in ids}}
    if len(ids) != len(set(ids)) or config != expected:
        reject("NATAL_POINT_PROVENANCE", "$.provider.natal_points", "point IDs and policies must match")
    for i, row in rows:
        lon = row.get("longitude_deg")
        try:
            valid = _finite(lon) and 0 <= lon < 360 and row == _row(row["object_id"], lon, houses)
            valid = valid and type(row["house_number"]) is int and type(row["sign_index"]) is int
        except (KeyError, TypeError, NatalPointError, StopIteration):
            valid = False
        if not valid:
            reject("NATAL_POINT_PLACEMENT", f"$.facts.objects[{i}]", "invalid point identity, geometry or house")
    return err
