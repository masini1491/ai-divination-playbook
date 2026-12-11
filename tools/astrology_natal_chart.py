#!/usr/bin/env python3
"""Draw two standalone SVG views of an admitted natal run. No astronomy here."""
from __future__ import annotations

import argparse
import hashlib
from html import escape
import json
import math
from pathlib import Path

try:
    from .astrology_natal_points import NatalPointError, house_for
    from .astrology_runtime import gate_bundle
except ImportError:  # direct script invocation
    from astrology_natal_points import NatalPointError, house_for
    from astrology_runtime import gate_bundle


SIGNS = "牡羊 金牛 雙子 巨蟹 獅子 處女 天秤 天蠍 射手 摩羯 水瓶 雙魚".split()
LABELS = dict(zip(
    "Sun Moon Mercury Venus Mars Jupiter Saturn Uranus Neptune Pluto NorthNode SouthNode PartOfFortune Ascendant Midheaven Descendant ImumCoeli Chiron Ceres Pallas Juno Vesta Vertex MeanBlackMoonLilith".split(),
    "太陽 月亮 水星 金星 火星 木星 土星 天王星 海王星 冥王星 北交點 南交點 福點 上升 天頂 下降 天底 凱龍星 穀神星 智神星 婚神星 灶神星 宿命點 平均黑月莉莉絲".split(),
    strict=True,
))
SHORT = dict(zip(LABELS, "日 月 水 金 火 木 土 天 海 冥 北 南 福 ASC MC DSC IC 凱 穀 智 婚 灶 宿 莉".split(), strict=True))
AXES = {"Ascendant", "Midheaven", "Descendant", "ImumCoeli"}
ASPECTS = {
    "conjunction": ("合相", "#82603b", "none"),
    "opposition": ("對分", "#a54946", "none"),
    "square": ("四分", "#a54946", "4 2"),
    "trine": ("三分", "#356781", "none"),
    "sextile": ("六分", "#356781", "2 3"),
}
INK, MUTED, PAPER, CARD = "#253f4b", "#53656b", "#f4f1e9", "#fdfbf5"
NAMES = ("natal-overview.svg", "natal-parameters.svg")
MAX_INPUT = 1_000_000


class ChartRefusal(ValueError):
    """The run has no admitted complete natal chart for this display."""


def _number(value, limit):
    return type(value) in (int, float) and 0 <= value < limit


def _placement(row, longitude_key):
    # Don't wrap a near-boundary label into the next sign just for display.
    lon, sign, degree = (row.get(k) for k in (longitude_key, "sign_index", "sign_degree"))
    if not (_number(lon, 360) and type(sign) is int and 0 <= sign < 12
            and _number(degree, 30) and math.isclose(lon, sign * 30 + degree, abs_tol=1e-7)):
        raise ChartRefusal("INCOMPLETE_CHART_GEOMETRY")
    return SIGNS[sign], _minutes(degree)


def _minutes(degree):
    d, m = divmod(int(degree * 60), 60)
    return f"{d:02d}°{m:02d}′"


def _admitted_view(run):
    request = run.get("normalized_request") if isinstance(run, dict) else None
    if (not isinstance(request, dict) or request.get("reading_mode") != "natal"
            or run.get("schema_name") != "astrology_reading_run"
            or run.get("schema_version") != "1.0.0"):
        raise ChartRefusal("NOT_NATAL")
    bundles, gates = run.get("fact_bundles"), run.get("runtime_gates")
    if not isinstance(bundles, dict) or not isinstance(gates, dict):
        raise ChartRefusal("MISSING_RUN_FACTS")
    bundle = bundles.get("natal")
    if not isinstance(bundle, dict) or bundle.get("reading_mode") != "natal":
        raise ChartRefusal("MISSING_RUN_FACTS")
    if bundle.get("birth_time_certainty") not in ("exact", "approximate"):
        raise ChartRefusal("NO_KNOWN_BIRTH_TIME")
    if bundle.get("fact_source") != "approved_provider" or bundle.get("calculation_verification") != "verified_provider":
        raise ChartRefusal("NO_VERIFIED_PROVIDER_FACTS")
    try:
        gate = gate_bundle(bundle)
    except (TypeError, ValueError, OverflowError, KeyError) as exc:
        raise ChartRefusal("INVALID_BUNDLE") from exc
    if run.get("status") != "admitted" or gate["status"] != "admitted" or gates.get("natal") != gate:
        raise ChartRefusal("FACT_GATE_NOT_ADMITTED")

    provider = bundle.get("provider")
    point_provenance = provider.get("natal_points", {}) if isinstance(provider, dict) else {}
    emitted_points = point_provenance.get("requested_object_ids", [])
    if request.get("natal_points", []) != emitted_points:
        raise ChartRefusal("NATAL_POINT_REQUEST_MISMATCH")
    config, facts = bundle["configuration"], bundle["facts"]
    house_system = config.get("house_system")
    objects, houses, aspects = (facts[k] for k in ("objects", "houses", "aspects"))
    if house_system not in ("Placidus", "Whole Sign"):
        raise ChartRefusal("NO_ADMITTED_HOUSE_SYSTEM")
    if len(houses) != 12 or sorted(row["house_number"] for row in houses) != list(range(1, 13)):
        raise ChartRefusal("INCOMPLETE_HOUSES")
    houses = sorted(houses, key=lambda row: row["house_number"])
    obj = {row["object_id"]: row for row in objects}
    if (len(obj) != len(objects) or set(obj) - LABELS.keys()
            or not (AXES | {"Sun", "Moon"}) <= obj.keys()):
        raise ChartRefusal("INCOMPLETE_CHART_OBJECTS")
    for row in objects:
        _placement(row, "longitude_deg")
    for row in houses:
        _placement(row, "cusp_longitude_deg")
    cusps = [row["cusp_longitude_deg"] for row in houses]
    spans = [(cusps[(i + 1) % 12] - lon) % 360 for i, lon in enumerate(cusps)]
    if not all(span > 0 for span in spans) or not math.isclose(sum(spans), 360):
        raise ChartRefusal("INCOMPLETE_HOUSES")

    ref = {row["fact_id"]: row for row in objects}
    for a in aspects:
        if (a.get("aspect") not in ASPECTS or a.get("left_ref") not in ref
                or a.get("right_ref") not in ref or not _number(a.get("orb_deg"), 360)):
            raise ChartRefusal("INVALID_ASPECT_FACT")
    return bundle, obj, houses, aspects, ref, cusps, spans


def _text(x, y, value, size=12, weight=500, anchor="start", color=INK):
    return (f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" fill="{color}">{escape(str(value))}</text>')


def _rect(x, y, w, h, fill, r=0, stroke="none"):
    return (f'<rect x="{x:.3f}" y="{y:.3f}" width="{w}" height="{h}" rx="{r}" '
            f'fill="{fill}" stroke="{stroke}"/>')


def _circle(p, r, fill, stroke="none"):
    return f'<circle cx="{p[0]:.3f}" cy="{p[1]:.3f}" r="{r}" fill="{fill}" stroke="{stroke}"/>'


def _line(a, b, color, width=1, opacity=1, dash="none"):
    return (f'<line x1="{a[0]:.3f}" y1="{a[1]:.3f}" x2="{b[0]:.3f}" y2="{b[1]:.3f}" '
            f'stroke="{color}" stroke-width="{width}" opacity="{opacity}" stroke-dasharray="{dash}"/>')


def _frame(height, title, description, certainty, system):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="390" height="{height}" viewBox="0 0 390 {height}" '
        'role="img" aria-labelledby="title desc" font-family="Noto Sans CJK TC, Microsoft JhengHei, PingFang TC, sans-serif">',
        f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>',
        _rect(0, 0, 390, height, PAPER),
        _text(18, 31, "西洋占星｜本命盤", 12, 700, color=MUTED),
        _text(18, 74, title, 32, 800),
        _text(18, 102, f"熱帶黃道・地心｜{system}", 12, 600, color=MUTED),
        _text(18, 124, ("出生時間為估計；四軸與宮位可能受影響" if certainty == "approximate"
                        else "已知出生時間｜依本次排盤資料繪製"), 11, 550, color=MUTED),
    ]


def _footer(height):
    return [_text(18, height - 15, "度分顯示截至整分｜只呈現排盤事實，不含解讀", 10, color=MUTED), "</svg>"]


def _wheel(obj, aspects, ref, cusps, spans):
    asc = obj["Ascendant"]["longitude_deg"]
    c = (195, 324)

    def point(longitude, radius):
        a = math.radians(180 + longitude - asc)
        return c[0] + radius * math.cos(a), c[1] - radius * math.sin(a)

    def xy(longitude, radius):
        return " ".join(f"{v:.3f}" for v in point(longitude, radius))

    def label(p, word, size=10, color=INK):
        return _text(p[0], p[1] + size * 0.35, word, size, 680, "middle", color)

    result = [_circle(c, 156, "#fcfaf6"), _circle(c, 79, "#fcfcf9", "#dcdcd3")]
    colors = ("#f1e5da", "#e7ecdf", "#f1ebdb", "#e1edf1")
    for i, sign in enumerate(SIGNS):
        a, b = 30 * i, 30 * (i + 1)
        result += [
            f'<path d="M {xy(a, 156)} A 156 156 0 0 0 {xy(b, 156)} L {xy(b, 134)} '
            f'A 134 134 0 0 1 {xy(a, 134)} Z" fill="{colors[i % 4]}"/>',
            _line(point(a, 134), point(a, 156), "#a4ada8", 0.7),
            label(point(a + 15, 145), sign),
        ]
    result += [_circle(c, 156, "none", "#a9b6b5"), _circle(c, 134, "none", "#a9b6b5")]
    for i, (lon, span) in enumerate(zip(cusps, spans, strict=True), 1):
        result += [
            _line(point(lon, 79), point(lon, 133), "#7d9c9e" if i in (1, 4, 7, 10) else "#c5cec7", 0.8),
            label(point(lon + span / 2, 87), i, 8),
        ]
    for a in aspects:
        left, right = (ref[a[k]]["longitude_deg"] for k in ("left_ref", "right_ref"))
        _, color, dash = ASPECTS[a["aspect"]]
        result.append(_line(point(left, 78), point(right, 78), color, 0.85, 0.59, dash))
    for key in sorted(AXES):
        lon = obj[key]["longitude_deg"]
        x, y = point(lon, 169)
        result += [_line(point(lon, 156), point(lon, 164), "#587888"),
                   _rect(x - 12, y - 7, 24, 14, "#254856", 6), label((x, y), SHORT[key], 8, "#fffefa")]

    # Spread only labels around the ring. Ticks/aspect endpoints stay at the actual longitudes.
    bodies = sorted((row["longitude_deg"], key) for key, row in obj.items() if key not in AXES)
    gaps = [(bodies[(i + 1) % len(bodies)][0] - lon) % 360 for i, (lon, _) in enumerate(bodies)]
    cut = (gaps.index(max(gaps)) + 1) % len(bodies)
    bodies = bodies[cut:] + bodies[:cut]
    ordered = [lon + (360 if lon < bodies[0][0] else 0) for lon, _ in bodies]
    offset = 11.5
    adjusted = []
    for lon in ordered:
        adjusted.append(max(lon, adjusted[-1] + offset) if adjusted else lon)
    # Keep cyclic separation even if the selected cut is smaller than the desired gap.
    for i in range(len(adjusted) - 1, 0, -1):
        adjusted[i] = min(adjusted[i], adjusted[0] + 360 - (len(adjusted) - i) * offset)
    shift = (sum(adjusted) - sum(ordered)) / len(adjusted)
    for (lon, key), target in zip(bodies, adjusted, strict=True):
        a, b = point(lon, 129), point(target - shift, 111)
        color = "#8f5432" if key in ("Sun", "Moon") else "#335a6c"
        sign, degree = _placement(obj[key], "longitude_deg")
        result += [f'<g data-object="{key}" data-longitude="{lon!r}"><title>{LABELS[key]} {sign} {degree}</title>',
                   _line(a, b, color, 0.65, 0.7), _circle(a, 1.7, color), _circle(b, 8.5, CARD, color),
                   label(b, SHORT[key], 8.7, color), "</g>"]
    return result


def _table(svg, y, title, labels, xs, rows):
    height = 55 + 24 * max(len(rows), 1)
    svg += [_rect(17, y, 356, height, CARD, 13, "#e2dfd5"),
            _text(28, y + 24, title, 14, 760),
            _text(360, y + 24, len(rows), 11, 650, "end", MUTED),
            _rect(28, y + 32, 334, 20, "#eeeee5", 4)]
    for x, label in zip(xs, labels, strict=True):
        svg.append(_text(x, y + 46, label, 10.5, 700))
    if not rows:
        svg.append(_text(32, y + 69, "本次未有符合准入條件的相位", 11, color=MUTED))
    for i, row in enumerate(rows):
        for j, (x, value) in enumerate(zip(xs, row, strict=True)):
            size = 9.5 if value == LABELS["MeanBlackMoonLilith"] else 11
            svg.append(_text(x, y + 69 + i * 24, value, size, 600 if j == 0 else 500))
        if i < len(rows) - 1:
            svg.append(_line((28, y + 76 + i * 24), (362, y + 76 + i * 24), "#e9e5da", 0.6))
    return y + height + 10


def _house_label(object_id, row, system, houses, cusps):
    angular_cusp = {"Descendant": 7, "ImumCoeli": 4}.get(object_id)
    if angular_cusp is not None:
        longitude = row["longitude_deg"]
        if system == "Placidus":
            delta = ((longitude - cusps[angular_cusp - 1] + 180) % 360) - 180
            if abs(delta) > 1e-7:
                raise ChartRefusal("ANGLE_CUSP_MISMATCH")
            return f"第 {angular_cusp} 宮宮頭"
        try:
            return f"第 {house_for(longitude, houses)} 宮"
        except NatalPointError as exc:
            raise ChartRefusal("ANGLE_HOUSE_UNAVAILABLE") from exc
    n = row.get("house_number")
    return f"第 {n} 宮" if n is not None else "—"


def render_chart(run, *, intent, text_only=False):
    """Return the two SVGs, or None when the request is not an output trigger."""
    if text_only or intent not in ("chart", "draw"):
        return None
    bundle, obj, houses, aspects, ref, cusps, spans = _admitted_view(run)
    certainty = bundle["birth_time_certainty"]
    system = bundle["configuration"]["house_system"]
    overview = _frame(638, "星盤總覽", "圓盤、十二宮、相位與上升、太陽、月亮摘要。", certainty, system)
    overview += [_rect(17, 141, 356, 382, CARD, 16, "#e2dfd5"),
                 *_wheel(obj, aspects, ref, cusps, spans),
                 _text(30, 508, f"主要相位 {len(aspects)} 組｜冷暖色區分相位，非吉凶", 10.5, 580, color=MUTED)]
    for i, key in enumerate(("Ascendant", "Sun", "Moon")):
        x = 17 + 120 * i
        sign, degree = _placement(obj[key], "longitude_deg")
        overview += [_rect(x, 535, 116, 72, ("#eaf1ed", "#f5e9dc", "#e9edf2")[i], 13, "#dddcd3"),
                     _text(x + 10, 554, LABELS[key], 11, 650), _text(x + 10, 579, sign, 21, 780),
                     _text(x + 10, 596, degree, 12, 600, color=MUTED)]
    overview += _footer(638)

    placements = []
    for key, name in LABELS.items():
        if key in obj:
            row = obj[key]
            sign, degree = _placement(row, "longitude_deg")
            house_label = _house_label(key, row, system, houses, cusps)
            motion = {"direct": "順行", "retrograde": "逆行", "stationary": "停滯"}.get(row.get("motion"), "—")
            placements.append((name, sign, degree, house_label, motion))
    cusp_rows = [(f"第 {h['house_number']} 宮", *_placement(h, "cusp_longitude_deg")) for h in houses]
    aspect_rows = [
        (f"{LABELS[ref[a['left_ref']]['object_id']]}／{LABELS[ref[a['right_ref']]['object_id']]}",
         ASPECTS[a["aspect"]][0], _minutes(a["orb_deg"])) for a in aspects
    ]
    y = 141
    height = y + sum(65 + 24 * max(len(rows), 1) for rows in (placements, cusp_rows, aspect_rows)) + 22
    detail = _frame(height, "詳細參數", "本命盤的天體、四軸、十二宮宮頭及主要相位。", certainty, system)
    y = _table(detail, y, "天體與四軸", ("項目", "星座", "度數", "宮位", "運行"), (32, 109, 178, 246, 321), placements)
    y = _table(detail, y, "十二宮宮頭", ("宮位", "星座", "度數"), (32, 151, 266), cusp_rows)
    _table(detail, y, "主要相位", ("組合", "相位", "容許度"), (32, 190, 289), aspect_rows)
    detail += _footer(height)
    return tuple(("\n".join(img) + "\n").encode("utf-8") for img in (overview, detail))


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("natal_run", type=Path, help="Original JSON output from this natal run")
    p.add_argument("output_dir", type=Path, help="New directory in this chat's isolated workspace")
    p.add_argument("--intent", required=True, choices=("chart", "draw", "interpretation"))
    p.add_argument("--text-only", action="store_true")
    args = p.parse_args()
    if args.text_only or args.intent == "interpretation":
        print(json.dumps({"status": "not_requested"}))
        return 0
    try:
        with args.natal_run.open("rb") as f:
            source = f.read(MAX_INPUT + 1)
        if len(source) > MAX_INPUT:
            raise ChartRefusal("RUN_TOO_LARGE")
        charts = render_chart(json.loads(source.decode("utf-8")), intent=args.intent)
        if charts is None:
            raise ChartRefusal("CHART_NOT_REQUESTED")
        args.output_dir.mkdir()  # fail closed rather than overwrite an existing artifact
        names = []
        try:
            for name, data in zip(NAMES, charts, strict=True):
                path = args.output_dir / name
                with path.open("xb") as f:
                    names.append(path)
                    f.write(data)
                if path.read_bytes() != data:
                    raise OSError("artifact read-back mismatch")
        except OSError:
            for path in names:
                path.unlink(missing_ok=True)
            args.output_dir.rmdir()
            raise
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError) as exc:
        # Avoid putting user input, source paths or chart facts into failure logs.
        reason = str(exc) if isinstance(exc, ChartRefusal) else "CHART_INPUT_OR_OUTPUT_UNAVAILABLE"
        print(json.dumps({"status": "not_rendered", "reason": reason}))
        return 2
    print(json.dumps({"status": "rendered", "input_sha256": _sha(source), "files": [
        {"name": name, "byte_size": len(data), "sha256": _sha(data)}
        for name, data in zip(NAMES, charts, strict=True)
    ]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
