#!/usr/bin/env python3
"""
build_home_art.py: draw the homepage's generated artwork and the centre data.

    python tools/build_home_art.py                 # redraw from tools/centres_geo.json
    python tools/build_home_art.py --geo PATH      # rebuild centres_geo.json first, from
                                                   # tools/centre_data.json plus the app's
                                                   # all_centres.json at PATH (read-only)

Writes, idempotently:
    tools/centres_geo.json   one record per centre page (committed source of truth)
    assets/img/fields.svg    the farmland tile behind the drive
    assets/centres.json      small file the search box fetches: [id, name, town, x, y, loops]
    index.html               the SVG between each <!-- art:NAME --> ... <!-- /art:NAME --> pair

Standard library only. Coordinates are plain numbers, so nothing here is a map
outline: Great Britain appears because the centres are where they are.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEO = ROOT / "tools" / "centres_geo.json"
K = 60  # map scale


def f(v: float) -> str:
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def project(lat: float, lon: float) -> tuple[float, float]:
    return (lon + 8) * math.cos(math.radians(54.5)) * K, (60.6 - lat) * K


# --- centres ---------------------------------------------------------------

def build_geo(all_centres: Path) -> None:
    out: dict[str, dict] = {}
    for c in json.loads(all_centres.read_text(encoding="utf8")):
        out[c["id"]] = {"id": c["id"], "name": c["name"], "town": c.get("town") or "", "lat": c["lat"], "lon": c["lon"], "loops": 0}
    for c in json.loads((ROOT / "tools" / "centre_data.json").read_text(encoding="utf8"))["centres"]:
        old = out.get(c["id"], {})
        out[c["id"]] = {"id": c["id"], "name": c["name"], "town": old.get("town") or c["area"], "lat": c["lat"], "lon": c["lng"], "loops": 1}
    rows = [out[k] for k in sorted(out)]
    pages = {p.stem for p in (ROOT / "test-centres").glob("*.html")} - {"index"}
    if {r["id"] for r in rows} != pages:
        raise SystemExit(f"centres and pages differ: {sorted({r['id'] for r in rows} ^ pages)}")
    GEO.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n", encoding="utf8", newline="\n")


def art_eyes(rows: list[dict]) -> str:
    """Eight latitude bands, south first, so they can light in turn."""
    pts = [(*project(r["lat"], r["lon"]), r["loops"]) for r in rows]
    ys = [p[1] for p in pts]
    lo, hi = min(ys), max(ys)
    bands: list[list] = [[] for _ in range(8)]
    for x, y, loops in pts:
        bands[min(7, int((hi - y) / (hi - lo) * 8))].append((x, y, loops))

    def d(items):  # relative moves keep this small; h0 with round caps is a dot
        out, px, py = [], 0.0, 0.0
        for x, y in sorted(items, key=lambda p: (round(p[1]), p[0])):
            x, y = round(x, 1), round(y, 1)
            out.append(("M" if not out else "m") + f(round(x - px, 1)) + ("" if round(y - py, 1) < 0 else " ") + f(round(y - py, 1)) + "h0")
            px, py = x, y
        return "".join(out)

    parts = []
    for i, b in enumerate(bands):
        w = d([(x, y) for x, y, l in b if not l])
        a = d([(x, y) for x, y, l in b if l])
        parts.append(f'<g style="--b:{i}">' + (f'<path d="{w}"/>' if w else "") + (f'<path class="hand" d="{a}"/>' if a else "") + "</g>")
    return f'<svg class="eyes" viewBox="0 0 352 655" aria-hidden="true" focusable="false">{"".join(parts)}<circle class="eye-ring" r="11" cx="-50" cy="-50"/></svg>'


# --- road scenes -----------------------------------------------------------

def dashes(r=1.5, n=17, start=1.2, w=.017, length=.3) -> str:
    """Centre-line dashes in a geometric series from the vanishing point (0,0).
    Scaling the group by r carries every dash onto the next, so a CSS scale
    reads as driving forward."""
    out = []
    for k in range(n):
        a = start * r ** k
        b = a * (1 + length)
        out.append(f"M{f(-a*w)} {f(a)}L{f(a*w)} {f(a)} {f(b*w)} {f(b)} {f(-b*w)} {f(b)}z")
    return "".join(out)


def studs(r=1.5, n=17, start=1.2) -> str:
    out = []
    for k in range(5, n):
        a = start * r ** k * 1.4
        s = a * .014
        out.append(f'<ellipse cx="0" cy="{f(a)}" rx="{f(s)}" ry="{f(s*.55)}"/>')
    return "".join(out)


def posts(r=1.5, n=16, start=1.2, x=2.05) -> tuple[str, str]:
    body, eye = [], []
    for k in range(5, n):
        a = start * r ** k
        h, w = a * .34, a * .035
        for sx in (-1, 1):
            cx = sx * a * x
            body.append(f"M{f(cx-w)} {f(a)}v{f(-h)}h{f(2*w)}v{f(h)}z")
            eye.append(f"M{f(cx-w)} {f(a-h*.86)}h{f(2*w)}v{f(h*.2)}h{f(-2*w)}z")
    return "".join(body), "".join(eye)


def tree(x, y, s, kind) -> str:
    if kind == 0:   # round oak
        return (f"M{f(x-s*.05)} {f(y)}v{f(-s*.4)}h{f(s*.1)}v{f(s*.4)}z"
                f"M{f(x-s*.42)} {f(y-s*.62)}a{f(s*.3)} {f(s*.3)} 0 0 1 {f(s*.22)}{f(-s*.3)}a{f(s*.26)} {f(s*.26)} 0 0 1 {f(s*.42)} 0"
                f"a{f(s*.3)} {f(s*.3)} 0 0 1 {f(s*.2)} {f(s*.32)}a{f(s*.22)} {f(s*.22)} 0 0 1{f(-s*.2)} {f(s*.3)}h{f(-s*.46)}a{f(s*.22)} {f(s*.22)} 0 0 1{f(-s*.18)}{f(-s*.32)}z")
    return f"M{f(x-s*.16)} {f(y)}q{f(-s*.06)}{f(-s*.7)} {f(s*.16)}{f(-s*1.15)}q{f(s*.22)} {f(s*.45)} {f(s*.16)} {f(s*1.15)}z"  # poplar


def hedgerow(x0, x1, y, seed, lo, hi) -> str:
    rnd = random.Random(seed)
    out, x = [], x0
    while x < x1:
        s = rnd.uniform(lo, hi)
        if rnd.random() < .72:
            out.append(tree(x, y + 3, s, 1 if rnd.random() < .22 else 0))
        x += s * rnd.uniform(.5, 1.25)
    bush = [f"M{x0} {f(y+10)}V{f(y-8)}"]
    x = x0
    while x < x1:
        w = rnd.uniform(18, 46)
        bush.append(f"q{f(w/2)}{f(-rnd.uniform(6, 16))} {f(w)} 0")
        x += w
    bush.append(f"V{f(y+10)}z")
    return "".join(bush + out)


def art_scene() -> str:
    body, eye = posts()
    rnd = random.Random(4)
    stars = "".join(f"M{rnd.randint(0,1600)} {rnd.randint(10,400)}h0" for _ in range(46))
    return f"""<svg class="scene" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false">
<path class="sc-stars" d="{stars}"/>
<g class="sc-far"><path d="M-80 600V470C90 392 210 396 360 452S640 500 800 474 1090 372 1270 398 1530 470 1680 440V600z"/></g>
<g class="sc-mid"><path d="M-80 620V540C80 486 260 476 430 520S700 560 860 548 1180 470 1340 480 1560 520 1680 500V620z"/><path class="sc-field" d="M1010 556C1130 500 1240 482 1340 486L1290 560zM120 560C160 516 250 494 330 502L420 560z"/></g>
<path class="sc-hedge" d="{hedgerow(-60, 690, 566, 7, 34, 92)}{hedgerow(910, 1660, 566, 12, 34, 92)}"/>
<path class="sc-verge" d="M-80 566H1680V920H-80z"/>
<g class="sc-ground" transform="translate(800 558)">
<path class="sc-road" d="M-6 0H6L640 350H-640z"/>
<path class="sc-beam" d="M-4 6H4L420 350H-420z"/>
<path class="sc-edge" d="M-5.4 0H-5L-566 350H-588zM5 0H5.4L588 350H566z"/>
<g class="sc-run"><path class="sc-dash" d="{dashes()}"/><g class="sc-stud">{studs()}</g><path class="sc-post" d="{body}"/><path class="sc-refl" d="{eye}"/></g>
</g></svg>"""


def art_windscreen() -> str:
    """The road through the glass. Same recipe as the hero, seen from the seat."""
    body, eye = posts(n=15)
    return f"""<svg class="ws-scene" viewBox="0 0 1200 640" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
<path class="sc-far" d="M0 420V290C120 236 260 240 400 282S700 300 860 260 1090 230 1200 262V420z"/>
<path class="sc-mid" d="M0 420V338C160 300 300 320 440 344S760 340 900 316 1100 304 1200 320V420z"/>
<path class="sc-hedge" d="{hedgerow(-20, 520, 362, 21, 40, 120)}{hedgerow(680, 1230, 362, 33, 40, 120)}"/>
<path class="sc-verge" d="M0 362H1200V640H0z"/>
<g transform="translate(600 354)"><path class="sc-road" d="M-5 0H5L560 290H-560z"/><path class="sc-beam" d="M-4 6H4L360 290H-360z"/><path class="sc-edge" d="M-4.6 0H-4.2L-496 290H-514zM4.2 0H4.6L514 290H496z"/>
<g class="ws-run"><path class="sc-dash" d="{dashes(n=16)}"/><g class="sc-stud">{studs(n=16)}</g><path class="sc-post" d="{body}"/><path class="sc-refl" d="{eye}"/></g></g></svg>"""


def fields_svg() -> str:
    """Farmland from above: hedged parcels, furrows and trees, as black and white
    at low opacity so one tile works on paper, verge green and dark mode.
    Tiles vertically and horizontally; text contrast is unaffected."""
    rnd = random.Random(11)
    W, H, nx, ny = 1600, 1500, 5, 5
    pt = {}
    for i in range(nx):
        for j in range(ny):
            pt[i, j] = (i * W / nx + rnd.uniform(-85, 85), j * H / ny + rnd.uniform(-80, 80))

    def P(i, j):
        x, y = pt[i % nx, j % ny]
        return x + (i // nx) * W, y + (j // ny) * H

    dark, light, furrow, hedge, trees = [], [], [], [], []
    for i in range(-1, nx + 1):
        for j in range(-1, ny + 1):
            q = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
            kind = random.Random((i % nx) * 31 + (j % ny) * 7 + 3).randrange(5)
            poly = "M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in q) + "z"
            if kind in (0, 1):
                (dark if kind else light).append(poly)
            if kind in (2, 0):
                a, b, c, d_ = q
                for k in range(1, 12):
                    t = k / 12
                    furrow.append(f"M{a[0]+(b[0]-a[0])*t:.0f} {a[1]+(b[1]-a[1])*t:.0f}L{d_[0]+(c[0]-d_[0])*t:.0f} {d_[1]+(c[1]-d_[1])*t:.0f}")
            hedge.append(f"M{q[1][0]:.0f} {q[1][1]:.0f}L{q[0][0]:.0f} {q[0][1]:.0f} {q[3][0]:.0f} {q[3][1]:.0f}")
            r2 = random.Random((i % nx) * 101 + (j % ny) * 13)
            for (x0, y0), (x1, y1) in ((q[0], q[1]), (q[0], q[3])):
                for _ in range(r2.randrange(1, 5)):
                    t, r = r2.random(), r2.randrange(9, 27)
                    trees.append(f"M{x0+(x1-x0)*t-r:.0f} {y0+(y1-y0)*t:.0f}a{r} {r} 0 1 0 {2*r} 0a{r} {r} 0 1 0-{2*r} 0")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<path fill="#000" fill-opacity=".045" d="{"".join(dark)}"/><path fill="#fff" fill-opacity=".045" d="{"".join(light)}"/>'
            f'<g fill="none"><path stroke="#000" stroke-opacity=".05" stroke-width="3" d="{"".join(furrow)}"/>'
            f'<path stroke="#2F6350" stroke-opacity=".2" stroke-width="7" stroke-linejoin="round" d="{"".join(hedge)}"/></g>'
            f'<path fill="#2F6350" fill-opacity=".22" d="{"".join(trees)}"/></svg>')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--geo", type=Path, help="path to the app's all_centres.json")
    args = ap.parse_args()
    if args.geo:
        build_geo(args.geo)
    rows = json.loads(GEO.read_text(encoding="utf8"))

    small = []
    for r in rows:
        x, y = project(r["lat"], r["lon"])
        small.append([r["id"], r["name"], "" if r["town"].lower() == r["name"].lower() else r["town"], round(x, 1), round(y, 1), r["loops"]])
    (ROOT / "assets" / "centres.json").write_text(json.dumps(small, ensure_ascii=False, separators=(",", ":")), encoding="utf8", newline="\n")

    (ROOT / "assets" / "img" / "fields.svg").write_text(fields_svg(), encoding="utf8", newline="\n")

    page = ROOT / "index.html"
    html = page.read_text(encoding="utf8")
    for name, art in {"scene": art_scene(), "windscreen": art_windscreen(), "eyes": art_eyes(rows)}.items():
        rx = re.compile(rf"(<!-- art:{name} -->).*?(<!-- /art:{name} -->)", re.S)
        html, n = rx.subn(lambda m: m[1] + art + m[2], html)
        if n != 1:
            raise SystemExit(f"index.html: expected one art:{name} slot, found {n}")
    page.write_text(html, encoding="utf8", newline="\n")
    print(f"{len(rows)} centres; index.html {page.stat().st_size/1024:.1f} KB")


if __name__ == "__main__":
    main()
