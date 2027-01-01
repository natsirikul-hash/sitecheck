r"""
sitecheck.sun_wind - sun and wind diagram for a site, true north up.

    python -m sitecheck.sun_wind examples/demo_house

Reads from the project folder:
    project.json   location {lat, lon}; wind {from_deg, label, source}; optional basemap
    site.parcel    lot sides as LineStrings in feet, x = east, y = true north

Writes sun_wind.png into the folder: the lot outline with street names, sunrise and sunset
directions for the solstices and equinox, solar-noon direction and height, the sun path
for each key day, and the prevailing wind. Sun angles are computed from lat/lon
(sitecheck.solar), so the same script works for any site.

Optional basemap (a map image you are allowed to use), in project.json:
    "basemap": {"image": "map.png", "site_px": [640, 505], "title": "..."}
adds a second panel with the site marked on the map. The image must have north up.
"""
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Polygon

from sitecheck.solar import KEY_DAYS, day_path, key_days

COLOURS = {"Summer solstice": "#c0392b", "Equinox": "#e67e22", "Winter solstice": "#d4ac0d"}
WIND = "#1f6f8b"


def vec(az, r=1.0):
    a = math.radians(az)
    return r * math.sin(a), r * math.cos(a)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def site_panel(ax, sides, days, wind, paths):
    pts = [s["coords"][0] for s in sides]
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    P = [(x - cx, y - cy) for x, y in pts]
    size = max(max(abs(x), abs(y)) for x, y in P)
    R = size * 1.35
    ax.set_aspect("equal"); ax.axis("off")
    ax.add_patch(Polygon(P, closed=True, fc="#a9c9a0", ec="#2e4d2a", lw=2))

    for s in sides:                                   # street names on street sides
        if not s.get("street"):
            continue
        (x1, y1), (x2, y2) = [(x - cx, y - cy) for x, y in s["coords"]]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
        ang = ang - 180 if ang > 90 else ang + 180 if ang < -90 else ang
        nx, ny = y2 - y1, -(x2 - x1)
        n = math.hypot(nx, ny); nx, ny = nx / n, ny / n
        if nx * mx + ny * my < 0:
            nx, ny = -nx, -ny
        ax.text(mx + nx * size * 0.18, my + ny * size * 0.18, s["street"], rotation=ang,
                ha="center", va="center", fontsize=12, weight="bold", color="#444")

    for name, d in days.items():                      # sunrise / sunset rays
        c = COLOURS[name]
        for az, ls in ((d["sunrise_az"], "-"), (d["sunset_az"], "--")):
            dx, dy = vec(az, R); ax.plot([0, dx], [0, dy], color=c, lw=2, ls=ls)
            tx, ty = vec(az, R * 1.08); ax.text(tx, ty, f"{az:.0f}°", color=c, fontsize=9, ha="center", va="center")
    for name, path in paths.items():                  # sun path, plan projection (higher sun = nearer centre)
        xs, ys = [], []
        for _, az, alt in path:
            dx, dy = vec(az, R * (1 - alt / 90)); xs.append(dx); ys.append(dy)
        ax.plot(xs, ys, color=COLOURS[name], lw=1, alpha=0.6, ls=":")
    for name, d in days.items():                      # solar noon
        dx, dy = vec(d["noon_az"], R * (1 - d["noon_alt"] / 90))
        ax.plot(dx, dy, "o", color=COLOURS[name], ms=7, mec="white")
        ax.text(dx + size * 0.04, dy, f"noon {d['noon_alt']:.0f}°", color=COLOURS[name], fontsize=8, va="center")

    if wind:
        dx, dy = vec(wind["from_deg"], R * 1.25)
        ax.add_patch(FancyArrowPatch((dx, dy), (dx * 0.55, dy * 0.55), color=WIND, lw=5,
                                     arrowstyle="-|>,head_width=8,head_length=12"))
        ax.text(dx * 0.95, dy * 0.95 + size * 0.1, wind.get("label", "wind"), color=WIND, fontsize=11,
                weight="bold", ha="center")
    ax.annotate("N", (-R * 1.2, R * 1.25), (-R * 1.2, R * 0.95), ha="center", fontsize=14, weight="bold",
                arrowprops=dict(arrowstyle="-|>", lw=2, color="black"))
    for name, c in COLOURS.items():
        ax.plot([], [], color=c, lw=2, label=name)
    ax.plot([], [], color="grey", lw=2, label="sunrise"); ax.plot([], [], color="grey", lw=2, ls="--", label="sunset")
    ax.plot([], [], color="grey", lw=1, ls=":", label="sun path (plan)")
    ax.legend(loc="lower left", fontsize=8, frameon=False)
    ax.set_xlim(-R * 1.35, R * 1.35); ax.set_ylim(-R * 1.3, R * 1.4)


def map_panel(ax, folder, bm, days, wind):
    from PIL import Image
    img = Image.open(os.path.join(folder, bm["image"])); W, H = img.size
    sx, sy = bm["site_px"]
    ax.imshow(img); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis("off")
    L = 0.25 * max(W, H)
    for name, d in days.items():
        for az, ls in ((d["sunrise_az"], "-"), (d["sunset_az"], "--")):
            dx, dy = vec(az, L); ax.plot([sx, sx + dx], [sy, sy - dy], color=COLOURS[name], lw=2, ls=ls)
    if wind:
        dx, dy = vec(wind["from_deg"], L * 1.3)
        ax.add_patch(FancyArrowPatch((sx + dx, sy - dy), (sx + dx * 0.12, sy - dy * 0.12), color=WIND, lw=5,
                                     arrowstyle="-|>,head_width=9,head_length=14"))
    ax.plot(sx, sy, marker="*", ms=22, color="white", mec="black", mew=1.5)
    ax.set_title(bm.get("title", "Site on map"), fontsize=12, loc="left")


def run(folder):
    proj = load(os.path.join(folder, "project.json"))
    lat, lon = proj["location"]["lat"], proj["location"]["lon"]
    feats = load(os.path.join(folder, "site.parcel"))["features"]
    sides = [{"coords": f["geometry"]["coordinates"], "street": f["properties"].get("street")}
             for f in feats if f["geometry"] and f["geometry"]["type"] == "LineString"]
    days = key_days(lat, lon)
    paths = {name: day_path(lat, lon, m, d) for name, (m, d) in KEY_DAYS.items()}
    wind = proj.get("wind")
    bm = proj.get("basemap")

    if bm:
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(16, 7.6), gridspec_kw={"width_ratios": [1.4, 1]})
        map_panel(a1, folder, bm, days, wind)
    else:
        fig, a2 = plt.subplots(figsize=(9, 8.5))
    site_panel(a2, sides, days, wind, paths)
    a2.set_title(f"{proj['name']} · true north up · {lat:.4f}, {lon:.4f}", fontsize=12, loc="left")
    src = wind.get("source", "") if wind else ""
    fig.text(0.01, 0.005, f"Sun angles computed from latitude/longitude (NOAA equations). Wind: {src}",
             fontsize=8, color="#444")
    out = os.path.join(folder, "sun_wind.png")
    plt.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)
    return out, days


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python -m sitecheck.sun_wind <project folder>")
    out, days = run(sys.argv[1])
    print(out)
    for name, d in days.items():
        print(f"{name:16s} sunrise {d['sunrise_az']:5.1f}°  sunset {d['sunset_az']:5.1f}°  "
              f"noon az {d['noon_az']:5.1f}° alt {d['noon_alt']:4.1f}°")
