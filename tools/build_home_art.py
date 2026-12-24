#!/usr/bin/env python3
"""
build_home_art.py: draw the homepage's generated artwork and the centre data.

    python tools/build_home_art.py                 # redraw from tools/centres_geo.json
    python tools/build_home_art.py --geo PATH      # rebuild centres_geo.json first, from
                                                   # tools/centre_data.json plus the app's
                                                   # all_centres.json at PATH (read-only)

Writes, idempotently:
    tools/centres_geo.json   one record per centre page (committed source of truth)
    assets/img/land-*.svg    the farmland tile behind the drive (day, night, deep green)
    assets/img/treeline*.svg the edge of the woods between the two halves of the drive
    assets/img/horizon*.svg  the skyline strip (day, dusk, night) for inner pages and the gantry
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


def cloud(x, y, s) -> str:
    """A flat-bottomed fair-weather cloud."""
    return (f"M{f(x-s)} {f(y)}a{f(s*.2)} {f(s*.2)} 0 0 1 {f(s*.12)}{f(-s*.37)}a{f(s*.33)} {f(s*.33)} 0 0 1 {f(s*.6)}{f(-s*.16)}"
            f"a{f(s*.42)} {f(s*.42)} 0 0 1 {f(s*.74)} {f(s*.1)}a{f(s*.23)} {f(s*.23)} 0 0 1 {f(s*.36)} {f(s*.43)}z")


def turbine(x, y, s, a) -> str:
    """A wind turbine; the rotor is its own group so the page can turn it."""
    blade = f"M{f(-s*.018)} 0L0 {f(-s*.56)} {f(s*.034)}{f(-s*.12)} {f(s*.018)} 0z"
    rotor = "".join(f'<path transform="rotate({r})" d="{blade}"/>' for r in (a, a + 120, a + 240))
    return (f'<g transform="translate({f(x)} {f(y)})"><path d="M{f(-s*.013)} 0h{f(s*.026)}L{f(s*.024)} {f(s)}h{f(-s*.048)}z"/>'
            f'<g class="sc-rotor">{rotor}</g><circle r="{f(s*.026)}"/></g>')


def fan(half, depth, n=9) -> str:
    """Mown stripes in the verge, running to the vanishing point."""
    out = []
    for sx in (-1, 1):
        for k in range(n):
            a = half * (1.12 + k * .62)
            b = a + half * .3
            out.append(f"M0 0L{f(sx*a)} {f(depth)}H{f(sx*b)}z")
    return "".join(out)


def light(uid) -> str:
    """Gradients shared by both road scenes. Colours come from home.css."""
    def grad(name, stops, extra='x2="0" y2="1"'):
        return f'<linearGradient id="{uid}{name}" {extra}>' + "".join(f'<stop offset="{o}" class="{c}"/>' for o, c in stops) + "</linearGradient>"
    return ("<defs>"
            + grad("s", ((0, "k1"), (.3, "k2"), (.5, "k3"), (.64, "k4")))
            + grad("f", ((0, "f1"), (1, "f2"))) + grad("m", ((0, "m1"), (1, "m2"))) + grad("h", ((0, "h1"), (1, "h2")))
            + grad("v", ((0, "v1"), (.3, "v2"), (1, "v3"))) + grad("r", ((0, "r1"), (.28, "r2"), (1, "r3")))
            + f'<radialGradient id="{uid}g"><stop offset="0" class="g1"/><stop offset=".35" class="g2"/><stop offset="1" class="g3"/></radialGradient></defs>')


FAR2 = "M-80 600V430C60 392 180 352 330 392S610 470 760 420 1010 330 1200 352 1500 330 1680 392V600z"
FAR = "M-80 600V470C90 392 210 396 360 452S640 500 800 474 1090 372 1270 398 1530 470 1680 440V600z"
MID = "M-80 620V540C80 486 260 476 430 520S700 560 860 548 1180 470 1340 480 1560 520 1680 500V620z"
FIELD = "M1010 556C1130 500 1240 482 1340 486L1290 560zM120 560C160 516 250 494 330 502L420 560z"
SPIRE = "M1504 506v-34h7l6-44 6 44h7v14h40v20z"


def art_scene() -> str:
    body, eye = posts()
    rnd = random.Random(4)
    stars = "".join(f"M{rnd.randint(0,1600)} {rnd.randint(10,400)}h0" for _ in range(70))
    clouds = cloud(1420, 150, 120) + cloud(1110, 96, 74) + cloud(60, 200, 96) + cloud(420, 84, 66) + cloud(760, 60, 90)
    return f"""<svg class="scene" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false">{light("a")}
<path fill="url(#as)" d="M0 0H1600V600H0z"/>
<path class="sc-stars" d="{stars}"/>
<circle cx="1432" cy="372" r="640" fill="url(#ag)"/><circle class="sc-sun" cx="1432" cy="372" r="50"/>
<path class="sc-cloud" d="{clouds}"/>
<g class="sc-far"><path class="sc-far2" d="{FAR2}"/><path fill="url(#af)" d="{FAR}"/><g class="sc-mill">{turbine(66, 330, 120, 12)}{turbine(186, 356, 88, 47)}{turbine(1540, 322, 104, 74)}</g></g>
<g class="sc-mid"><path fill="url(#am)" d="{MID}"/><path class="sc-field" d="{FIELD}"/><path class="sc-spire" d="{SPIRE}"/></g>
<path fill="url(#ah)" d="{hedgerow(-60, 690, 566, 7, 34, 92)}{hedgerow(910, 1660, 566, 12, 34, 92)}"/>
<path fill="url(#av)" d="M-80 566H1680V920H-80z"/>
<g class="sc-ground" transform="translate(800 558)">
<path class="sc-mow" d="{fan(640, 350)}"/>
<path fill="url(#ar)" d="M-6 0H6L640 350H-640z"/>
<path class="sc-beam" d="M-4 6H4L420 350H-420z"/>
<path class="sc-edge" d="M-5.4 0H-5L-566 350H-588zM5 0H5.4L588 350H566z"/>
<g class="sc-run"><path class="sc-dash" d="{dashes()}"/><g class="sc-stud">{studs()}</g><path class="sc-post" d="{body}"/><path class="sc-refl" d="{eye}"/></g>
</g></svg>"""


def art_windscreen() -> str:
    """The road through the glass. Same recipe as the hero, seen from the seat."""
    body, eye = posts(n=15)
    return f"""<svg class="ws-scene" viewBox="0 0 1200 640" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">{light("b")}
<path fill="url(#bs)" d="M0-190H1200V400H0z"/>
<circle cx="236" cy="236" r="520" fill="url(#bg)"/><circle class="sc-sun" cx="236" cy="236" r="40"/>
<path class="sc-cloud" d="{cloud(960, 120, 120)}{cloud(330, 84, 76)}{cloud(1130, 210, 60)}"/>
<path class="sc-far2" d="M0 420V268C140 214 250 206 380 250S690 290 850 222 1080 196 1200 226V420z"/>
<path fill="url(#bf)" d="M0 420V290C120 236 260 240 400 282S700 300 860 260 1090 230 1200 262V420z"/>
<g class="sc-mill">{turbine(1010, 148, 96, 20)}{turbine(1092, 160, 74, 80)}</g>
<path fill="url(#bm)" d="M0 420V338C160 300 300 320 440 344S760 340 900 316 1100 304 1200 320V420z"/>
<path fill="url(#bh)" d="{hedgerow(-20, 520, 362, 21, 40, 120)}{hedgerow(680, 1230, 362, 33, 40, 120)}"/>
<path fill="url(#bv)" d="M0 362H1200V640H0z"/>
<g transform="translate(600 354)"><path class="sc-mow" d="{fan(560, 290, 6)}"/><path fill="url(#br)" d="M-5 0H5L560 290H-560z"/><path class="sc-beam" d="M-4 6H4L360 290H-360z"/><path class="sc-edge" d="M-4.6 0H-4.2L-496 290H-514zM4.2 0H4.6L514 290H496z"/>
<g class="ws-run"><path class="sc-dash" d="{dashes(n=16)}"/><g class="sc-stud">{studs(n=16)}</g><path class="sc-post" d="{body}"/><path class="sc-refl" d="{eye}"/></g></g></svg>"""


# --- the same skyline as a strip, for CSS backgrounds ------------------------

SKYLINES = {   # far2, far top/bottom, mid top/bottom, field, hedge top/bottom, verge top/bottom
    "": ("#C5CFC4", "#A3B9AE", "#C9CDB0", "#7FA57F", "#A3B77F", "#C9BB6C", "#356B4F", "#1F4B3A", "#84A85C", "#3F7A4F"),
    "-dusk": ("#B98A7C", "#8E7079", "#C98F70", "#5C5B66", "#7E6A62", "#8A6A56", "#33403F", "#222D30", "#4B5B46", "#33463C"),
    "-night": ("#16222A", "#1A2A31", "#21343A", "#14262A", "#1B3231", "#1D3835", "#0D1D19", "#081210", "#12342A", "#0E2A20"),
}


def skyline_svg(name) -> str:
    f2, fa, fb, ma, mb, fi, ha, hb, va, vb = SKYLINES[name]
    def g(i, a, b):
        return f'<linearGradient id="{i}" x2="0" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'
    hedge = hedgerow(-60, 690, 566, 7, 34, 92) + hedgerow(660, 1660, 566, 12, 34, 92)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 300 1600 400" width="1600" height="400"><defs>{g("f",fa,fb)}{g("m",ma,mb)}{g("h",ha,hb)}{g("v",va,vb)}</defs>'
            f'<path fill="{f2}" d="{FAR2}"/><path fill="url(#f)" d="{FAR}"/><path fill="url(#m)" d="{MID}"/><path fill="{fi}" d="{FIELD}"/><path fill="{ma}" d="{SPIRE}"/>'
            f'<path fill="url(#h)" d="{hedge}"/><path fill="url(#v)" d="M-80 566H1680V710H-80z"/></svg>\n')


# --- farmland from above -----------------------------------------------------

LANDS = {   # parcels, furrow, hedge, tree, tree light, shadow, roof
    "day": (("#D5DDB6", "#EADFB0", "#C3D3A2", "#F0DC84", "#DCCBA6", "#B7CC9B", "#E3E6C4"), "#6B6A3A", "#7DA069", "#6F9A62", "#8DB478", ("#3C5535", ".26"), "#B4694A"),
    "night": (("#141B1D", "#172122", "#121A1B", "#1A2524", "#161D1F", "#152020", "#131C1D"), "#000", "#21352D", "#1E352B", "#2A4839", ("#000", ".4"), "#3A2A24"),
    "deep": (("#0C4333", "#0F4A38", "#0A3A2C", "#13523E", "#0B3F30", "#0D4635", "#0A3D2E"), "#062A20", "#175C46", "#165842", "#1F6B51", ("#04201A", ".5"), "#5A3A2C"),
}


def land_svg(name) -> str:
    """Hedged parcels, furrows, woods, a farm and a flock, lit from the top left
    so every tree throws a shadow. Tiles in both directions."""
    fills, furrow_c, hedge_c, tree_c, lit_c, (sh, sh_o), roof = LANDS[name]
    rnd = random.Random(11)
    W, H, nx, ny = 1600, 1500, 5, 5
    pt = {(i, j): (i * W / nx + rnd.uniform(-85, 85), j * H / ny + rnd.uniform(-80, 80)) for i in range(nx) for j in range(ny)}

    def P(i, j):
        x, y = pt[i % nx, j % ny]
        return x + (i // nx) * W, y + (j // ny) * H

    parcels, furrow, hedge, trees = {}, [], [], []
    for i in range(-1, nx + 1):
        for j in range(-1, ny + 1):
            q = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
            kind = random.Random((i % nx) * 31 + (j % ny) * 7 + 3).randrange(len(fills))
            parcels.setdefault(kind, []).append("M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in q) + "z")
            if kind in (1, 3, 4):
                a, b, c, d_ = q
                n = 18
                for k in range(1, n):
                    t = k / n
                    if max(a[0], b[0], c[0], d_[0]) < 0 or min(a[0], b[0], c[0], d_[0]) > W or max(a[1], b[1], c[1], d_[1]) < 0 or min(a[1], b[1], c[1], d_[1]) > H:
                        break
                    furrow.append(f"M{a[0]+(b[0]-a[0])*t:.0f} {a[1]+(b[1]-a[1])*t:.0f}L{d_[0]+(c[0]-d_[0])*t:.0f} {d_[1]+(c[1]-d_[1])*t:.0f}")
            hedge.append(f"M{q[1][0]:.0f} {q[1][1]:.0f}L{q[0][0]:.0f} {q[0][1]:.0f} {q[3][0]:.0f} {q[3][1]:.0f}")
            r2 = random.Random((i % nx) * 101 + (j % ny) * 13)
            for (x0, y0), (x1, y1) in ((q[0], q[1]), (q[0], q[3])):
                for _ in range(r2.randrange(2, 6)):
                    t, r = r2.random(), r2.randrange(9, 25)
                    trees.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r))
            if (i % nx, j % ny) in ((1, 1), (4, 3), (0, 4)):   # a small wood in the corner
                for _ in range(16):
                    trees.append((q[0][0] + 26 + r2.random() * 120, q[0][1] + 26 + r2.random() * 90, r2.randrange(14, 27)))

    trees = [t for t in trees if -45 < t[0] < W + 45 and -45 < t[1] < H + 45]

    def dots(dx, dy, k=1.0):
        return "".join(f"M{x+dx-r*k:.0f} {y+dy:.0f}a{r*k:.0f} {r*k:.0f} 0 1 0 {2*round(r*k)} 0a{r*k:.0f} {r*k:.0f} 0 1 0-{2*round(r*k)} 0" for x, y, r in trees)

    farm = (f'<g transform="translate(1180 1010) rotate(-14)"><path fill="{sh}" fill-opacity="{sh_o}" d="M10 12h74v44H10zM98 24h40v64H98z"/>'
            f'<path fill="{roof}" d="M0 0h74v44H0zM88 12h40v64H88z"/><path fill="#000" fill-opacity=".18" d="M0 22h74v22H0zM108 12h20v64h-20z"/></g>')
    fr = random.Random(5)
    flock = [] if name == "deep" else [(240 + fr.random() * 130, 690 + fr.random() * 90) for _ in range(17)]
    sheep = "".join(f"M{x:.0f} {y:.0f}h5" for x, y in flock)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">']
    out += [f'<path fill="{fills[k]}" d="{"".join(v)}"/>' for k, v in sorted(parcels.items())]
    hd = "".join(hedge)
    out.append(f'<g fill="none"><path stroke="{furrow_c}" stroke-opacity=".13" stroke-width="3" d="{"".join(furrow)}"/>'
               f'<path stroke="{sh}" stroke-opacity="{sh_o}" stroke-width="8" transform="translate(4 5)" d="{hd}"/><path stroke="{hedge_c}" stroke-width="8" stroke-linejoin="round" d="{hd}"/>'
               f'<path stroke="{"#5b6660" if name != "day" else "#fff"}" stroke-width="7" stroke-linecap="round" d="{sheep}"/></g>')
    if name == "deep":   # text sits straight on this one, so keep it plain
        farm = ""
    out.append(f'<path fill="{sh}" fill-opacity="{sh_o}" d="{dots(7, 9)}"/>{farm}<path fill="{tree_c}" d="{dots(0, 0)}"/><path fill="{lit_c}" d="{dots(-3, -4, .55)}"/></svg>\n')
    return "".join(out)


def treeline_svg(night=False) -> str:
    """The edge of the woods, where the farmland ends and the coach begins."""
    rnd = random.Random(8)
    W, trees = 800, []
    for row, (y, n, lo, hi) in enumerate(((44, 19, 20, 34), (74, 19, 26, 38), (108, 17, 30, 44), (150, 17, 30, 42), (186, 18, 22, 34))):
        for k in range(n):
            trees.append((row, k * W / n + rnd.uniform(-12, 12), y + rnd.uniform(-12, 12), rnd.uniform(lo, hi)))
    fills = ("#2A7A5B", "#1F6B51", "#165842", "#12513D", "#0F4A38") if not night else ("#1B4536", "#173F31", "#143C2F", "#10402F", "#0F4434")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} 230" width="{W}" height="230"><path fill="#0F4A38" d="M0 62H{W}V178H0z"/>']
    for row, x, y, r in trees:
        for xx in ((x, x + W) if x < 60 else (x, x - W) if x > W - 60 else (x,)):
            out.append(f'<circle cx="{xx+6:.0f}" cy="{y+9:.0f}" r="{r:.0f}" fill="#04201A" fill-opacity=".34"/><circle cx="{xx:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="{fills[row]}"/>'
                       f'<circle cx="{xx-r*.22:.0f}" cy="{y-r*.26:.0f}" r="{r*.55:.0f}" fill="#fff" fill-opacity=".06"/>')
    out.append(f'</svg>\n')
    return "".join(out)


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

    files = {f"land-{n}": land_svg(n) for n in LANDS}
    files |= {f"horizon{n}": skyline_svg(n) for n in SKYLINES}
    files |= {"treeline": treeline_svg(), "treeline-night": treeline_svg(True)}
    for name, svg in files.items():
        (ROOT / "assets" / "img" / f"{name}.svg").write_text(svg, encoding="utf8", newline="\n")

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
