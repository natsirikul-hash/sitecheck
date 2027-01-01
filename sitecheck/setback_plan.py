"""
sitecheck.setback_plan - every setback on every side of the lot, before drawing the building.

    python -m sitecheck.setback_plan examples/demo_house

Reads site.parcel. Each lot side lists all its setbacks, conditional ones included:

    "setbacks": [
      {"ft": 15, "when": "wall with openings", "status": "CLEAR", "source": "Sec. 5"},
      {"ft": 10, "when": "wall without openings", "status": "CONDITION", "source": "Sec. 5"}]

status: CLEAR (applies as it stands), CONDITION (only if "when" is met), APPROVAL (needs a permit or
board decision), INTERPRET (ask the official). A side with no "setbacks" is drawn red as MISSING.

Optional, top level of site.parcel:
    "setback_cases": [{"name": "...", "use": {"BC": 15, "CD": 40}, "exclude": ["flood"], "design": true}]
Sides left out of "use" take their largest setback. Without cases, the tool draws the largest setback on
every side (safe) and the smallest on every side (every condition met). The first case is the filled one.

Optional site.context (GeoJSON, same coordinates): existing buildings, flood limits, contours, labels.
Feature properties: kind = exclusion | building | line | point | label, id, label, color.

Writes setback_plan.png and setbacks.dxf (metres, x = east, y = true north; one layer per item).
"""
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from shapely.geometry import LineString, Polygon, shape

M = 0.3048
STYLE = {"CLEAR": ("#b3261e", "-"), "CONDITION": ("#c77700", "--"), "APPROVAL": ("#7b3fa0", "-."),
         "INTERPRET": ("#1f5fa8", (0, (5, 2)))}
MEANING = {"CLEAR": "applies as it stands", "CONDITION": "only if the condition is met",
           "APPROVAL": "needs approval first", "INTERPRET": "ask the official"}
FILL = ["#2f9e5b", "#1f5fa8", "#c77700", "#7b3fa0", "#444444"]


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def polys(g):
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and q.area > 1]


def lines(g):
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "LineString" and q.length > 0.5]


def read(folder):
    par = load(os.path.join(folder, "site.parcel"))
    sides = [f for f in par["features"] if f["geometry"]["type"] == "LineString"]
    lot = Polygon([s["geometry"]["coordinates"][0] for s in sides])
    if not lot.is_valid:
        raise ValueError("site.parcel: the sides must run in order around the lot")
    p = os.path.join(folder, "site.context")
    return par, sides, lot, (load(p)["features"] if os.path.exists(p) else [])


def strip(lot, coords, d):
    """The strip of width d along one side. On a convex lot it runs the full width of the lot."""
    (ax, ay), (bx, by) = coords[0], coords[-1]
    if lot.convex_hull.area - lot.area < 1e-3 * lot.area:
        L = math.hypot(bx - ax, by - ay)
        k = 10 * math.sqrt(lot.area) / L
        dx, dy = (bx - ax) * k, (by - ay) * k
        return LineString([(ax - dx, ay - dy), (bx + dx, by + dy)]).buffer(d, cap_style=2)
    return LineString(coords).buffer(d, quad_segs=32)


def envelope(lot, sides, use, blocked=()):
    """Lot minus the setback strip of every side, minus the blocked areas."""
    g = lot
    for s in sides:
        q = s["properties"]
        d = use.get(q["seg"])
        if d is None:
            d = max([x["ft"] for x in q.get("setbacks", [])], default=0)
        if d:
            g = g.difference(strip(lot, s["geometry"]["coordinates"], d))
    for b in blocked:
        g = g.difference(b)
    return g


def cases(par, sides):
    if par.get("setback_cases"):
        return par["setback_cases"]
    low = {s["properties"]["seg"]: min(x["ft"] for x in s["properties"]["setbacks"])
           for s in sides if s["properties"].get("setbacks")}
    return [{"name": "Safe: largest setback on every side", "use": {}},
            {"name": "Smallest: every condition met", "use": low}]


def results(par, sides, lot, ctx):
    ex = {f["properties"]["id"]: shape(f["geometry"]).buffer(0) for f in ctx if f["properties"]["kind"] == "exclusion"}
    out = []
    for c in cases(par, sides):
        g = envelope(lot, sides, c.get("use", {}), [ex[k] for k in c.get("exclude", ex)])
        parts = sorted(polys(g), key=lambda q: -q.area)
        out.append((c, parts, sum(q.area for q in parts[1:]) * M * M))
    return out


def write_dxf(path, items):
    """Minimal R12 DXF. items: (layer, colour number, closed, [(x_ft, y_ft)])"""
    o = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "0", "ENDSEC", "0", "SECTION", "2", "TABLES",
         "0", "TABLE", "2", "LAYER", "70", str(len({i[0] for i in items}))]
    seen = set()
    for lay, col, _, _ in items:
        if lay not in seen:
            seen.add(lay)
            o += ["0", "LAYER", "2", lay, "70", "0", "62", str(col), "6", "CONTINUOUS"]
    o += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
    for lay, _, closed, pts in items:
        o += ["0", "POLYLINE", "8", lay, "66", "1", "70", "1" if closed else "0"]
        for x, y in pts:
            o += ["0", "VERTEX", "8", lay, "10", f"{x * M:.4f}", "20", f"{y * M:.4f}", "30", "0.0"]
        o += ["0", "SEQEND", "8", lay]
    o += ["0", "ENDSEC", "0", "EOF"]
    with open(path, "w", encoding="ascii") as fh:
        fh.write("\n".join(o) + "\n")


def run(folder):
    par, sides, lot, ctx = read(folder)
    name = load(os.path.join(folder, "project.json"))["name"]
    res = results(par, sides, lot, ctx)
    fig, (ax, tx) = plt.subplots(1, 2, figsize=(19, 12.5), gridspec_kw={"width_ratios": [1.25, 1]})
    xy = lambda c: ([p[0] * M for p in c], [p[1] * M for p in c])
    dxf = [("LOT", 7, True, list(lot.exterior.coords)[:-1])]

    for f in ctx:
        q, g = f["properties"], shape(f["geometry"])
        col = q.get("color", "#777777")
        if q["kind"] in ("exclusion", "building"):
            for z in polys(g):
                ax.fill(*xy(z.exterior.coords), fc=col, ec=col, alpha=0.28 if q["kind"] == "exclusion" else 0.45, lw=1.2,
                        zorder=2 if q["kind"] == "exclusion" else 6)
                dxf.append((("NO_BUILD_" if q["kind"] == "exclusion" else "EXISTING_") + str(q["id"]).upper(),
                            5 if q["kind"] == "exclusion" else 8, True, list(z.exterior.coords)[:-1]))
        elif q["kind"] == "line":
            ax.plot(*xy(g.coords), color=col, lw=q.get("lw", 0.5), zorder=1)
        elif q["kind"] == "point":
            ax.plot(g.x * M, g.y * M, "o", color=col, ms=7, zorder=9)
        if q.get("label"):
            c = g.representative_point()
            lx, ly = q.get("label_at", (c.x, c.y))
            ax.text(lx * M, ly * M, q["label"], color=q.get("text", "#222222"), fontsize=9.5, ha="center", va="center",
                    zorder=12, rotation=q.get("rotation", 0))

    for i, (c, parts, _) in enumerate(res):
        col = FILL[i % len(FILL)]
        for z in parts[:1]:
            ax.fill(*xy(z.exterior.coords), fc=col if i == 0 else "none", ec=col, alpha=0.5 if i == 0 else 1,
                    lw=1.5 if i == 0 else 2, zorder=4 if i == 0 else 7)
            dxf.append((f"ENVELOPE_{i + 1}", [3, 5, 30, 6, 8][i % 5], True, list(z.exterior.coords)[:-1]))

    rows = []
    for si, s in enumerate(sides):
        q = s["properties"]
        seg = LineString(s["geometry"]["coordinates"])
        a, b = seg.coords
        missing = not q.get("setbacks")
        ax.plot(*xy(seg.coords), color="#d00000" if missing else "#111111", lw=5 if missing else 2.6, zorder=8)
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        L = seg.length
        n = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)
        if lot.contains(LineString([mid, (mid[0] + n[0], mid[1] + n[1])]).interpolate(1)):
            n = (-n[0], -n[1])
        off = 0.045 * math.sqrt(lot.area)
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        ang = ang - 180 if ang > 90 else ang + 180 if ang < -90 else ang
        ax.text((mid[0] + n[0] * off) * M, (mid[1] + n[1] * off) * M,
                f"{q['seg']}  {q.get('label') or q.get('street') or q['side']}  {q['len_ft'] * M:.2f} m", rotation=ang,
                ha="center", va="center", fontsize=11, weight="bold", zorder=12)
        if missing:
            rows.append((q["seg"], None, None))
            continue
        for k, x in enumerate(sorted(q["setbacks"], key=lambda x: -x["ft"]), 1):
            code = f"{q['seg']}{k}"
            col, ls = STYLE[x["status"]]
            inner = strip(lot, seg.coords, x["ft"]).boundary.intersection(lot.buffer(-0.01))
            for z in lines(inner):
                ax.plot(*xy(z.coords), color=col, ls=ls, lw=1.7, zorder=5)
                dxf.append((f"SETBACK_{code}_{x['ft']:g}FT".replace(".", "_"), {"CLEAR": 1, "CONDITION": 30, "APPROVAL": 6, "INTERPRET": 5}[x["status"]],
                            False, list(z.coords)))
            zs = lines(inner)
            if zs:
                z = max(zs, key=lambda z: z.length)
                pt = z.interpolate((0.08 + 0.05 * k + 0.05 * (si % 3)) if k % 2 else (0.94 - 0.05 * k), normalized=True)
                ax.text(pt.x * M, pt.y * M, code, fontsize=9, weight="bold", color="white", ha="center", va="center",
                        zorder=13, bbox=dict(boxstyle="round,pad=0.22", fc=col, ec="white", lw=0.8))
            rows.append((code, x, q))

    x0, y0, x1, y1 = [v * M for v in lot.bounds]
    pad = 0.13 * max(x1 - x0, y1 - y0)
    ax.set_xlim(x0 - pad, x1 + pad); ax.set_ylim(y0 - pad, y1 + pad)
    ax.annotate("N", (x0 - pad * 0.5, y1 + pad * 0.7), (x0 - pad * 0.5, y1 - pad * 0.3), fontsize=15, weight="bold", ha="center",
                arrowprops=dict(arrowstyle="-|>", lw=2, color="black"))
    bar = 10 if x1 - x0 > 25 else 5
    ax.plot([x0 - pad * 0.7, x0 - pad * 0.7 + bar], [y0 - pad * 0.75] * 2, color="black", lw=4)
    ax.text(x0 - pad * 0.7 + bar / 2, y0 - pad * 0.62, f"{bar} m", ha="center", fontsize=10)
    ax.set_aspect("equal"); ax.axis("off")
    ax.set_title(f"{name}: setbacks on every side (true north up)", loc="left", fontsize=15, weight="bold")

    import textwrap
    tx.axis("off"); tx.set_xlim(0, 1); tx.set_ylim(0, 1)
    y = 0.985
    dy = 0.0195
    def put(x, s, **k):
        tx.text(x, y, s, fontsize=k.pop("fs", 11), va="top", **k)
    put(0, "Where the building may go", weight="bold", fs=14); y -= 0.036
    for i, (c, parts, rest) in enumerate(res):
        col = FILL[i % len(FILL)]
        tx.add_patch(plt.Rectangle((0, y - 0.019), 0.035, 0.017, fc=col if i == 0 else "white", ec=col, lw=2, alpha=0.6 if i == 0 else 1))
        area = parts[0].area * M * M if parts else 0
        put(0.05, f"{area:,.0f} m²", weight="bold")
        t = textwrap.wrap(c["name"] + (f" (+{rest:,.0f} m² in separate pieces, not drawn)" if rest >= 1 else ""), 66)
        for j, ln in enumerate(t):
            put(0.19, ln); y -= dy
        y -= 0.008
    y -= 0.016
    put(0, "Setbacks, measured from the lot line", weight="bold", fs=14); y -= 0.036
    last = None
    for code, x, q in rows:
        if x is None:
            put(0, f"{code}: MISSING, find this side's setback before designing", color="#d00000", weight="bold"); y -= dy + 0.01
            continue
        if q["seg"] != last:
            last = q["seg"]
            put(0, f"{q['seg']}  {q.get('label') or q.get('street') or q['side']}", weight="bold"); y -= dy + 0.003
        put(0.02, code, color=STYLE[x["status"]][0], weight="bold")
        put(0.10, f"{x['ft'] * M:.1f} m ({x['ft']:g} ft)")
        for ln in textwrap.wrap(f"{x['when']}  [{x.get('source', 'no source')}]", 62):
            put(0.31, ln, fs=10.5); y -= dy
        y -= 0.004
    y -= 0.016
    used = [k for k in STYLE if any(r[1] and r[1]["status"] == k for r in rows)]
    for k in used:
        tx.plot([0, 0.06], [y - 0.008] * 2, color=STYLE[k][0], ls=STYLE[k][1], lw=2)
        put(0.08, f"{k}: {MEANING[k]}", fs=10.5); y -= dy + 0.003
    if par.get("setback_note"):
        y -= 0.008
        for ln in textwrap.wrap(par["setback_note"], 92):
            put(0, ln, fs=10, color="#444444"); y -= dy * 0.92
    out = os.path.join(folder, "setback_plan.png")
    fig.tight_layout(); fig.savefig(out, dpi=115, bbox_inches="tight", pad_inches=0.25); plt.close(fig)
    write_dxf(os.path.join(folder, "setbacks.dxf"), dxf)
    return out, [(c["name"], (p[0].area if p else 0) * M * M, rest) for c, p, rest in res]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python -m sitecheck.setback_plan <project folder>")
    out, rs = run(sys.argv[1])
    print(out)
    for n, a, rest in rs:
        print(f"{a:8.1f} m2  {n}" + (f"  (+{rest:.1f} in separate pieces)" if rest >= 1 else ""))
