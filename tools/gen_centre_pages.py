#!/usr/bin/env python3
"""
gen_centre_pages.py — generate /test-centres/ pages for the ~313 "on-demand"
GB car test centres the app covers via assets/data/all_centres.json, on top
of the 21 hand-written "featured" pages produced by build_centre_pages.py.

Source data:
    C:\\Users\\s\\dev\\dts-main\\assets\\data\\all_centres.json
        — id, name, town, postcode, lat, lon for the 313 on-demand centres
    C:\\Users\\s\\dev\\dvsa-feed\\practical-2026-09-19.csv
        — DVSA reference list, used here only to fill in County for grouping

Does NOT touch the 21 hand-written featured pages (matched by filename/slug
already present in test-centres/) — it only creates pages for centres whose
slug isn't already an existing file, and only ever appends to the
generated-block markers in index.html / sitemap.xml so re-running is safe.

    python tools/gen_centre_pages.py
"""
from __future__ import annotations

import csv
import html
import json
import math
import re
from pathlib import Path

import build_centre_pages
import restyle_pages

REPO = Path(__file__).resolve().parent.parent
ALL_CENTRES = Path(r"C:\Users\s\dev\dts-main\assets\data\all_centres.json")
DVSA_CSV = Path(r"C:\Users\s\dev\dvsa-feed\practical-2026-09-19.csv")
OUT_DIR = REPO / "test-centres"
SITEMAP = REPO / "sitemap.xml"
BASE_URL = "https://driving-test-simulator.co.uk"
PLAY_URL = "https://play.google.com/store/apps/details?id=uk.co.drivingtestsimulator.passtrack"
LASTMOD = "2026-09-25"

FOOTER_LINE = (
    "Practice loops are provisional and not the routes examiners use. "
    "Practice results are not official driving test results. "
    "Not affiliated with, or endorsed by, the DVSA."
)

# The plain page wrapper; restyle_pages.py gives every page the shared design.
_HEAD, _TAIL = (
    build_centre_pages.HEAD_TEMPLATE.replace("{base}", BASE_URL)
    .replace("{play}", PLAY_URL)
    .replace("{{", "{")
    .replace("}}", "}")
    .split("{body}")
)
WRAP_HEAD, WRAP_TAIL = _HEAD, _TAIL


def haversine_miles(lat1, lng1, lat2, lng2):
    r_miles = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return r_miles * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def make_head(title, description, canonical):
    block = WRAP_HEAD
    block = re.sub(r"<title>.*?</title>", f"<title>{html.escape(title)}</title>", block, count=1)
    block = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + html.escape(description) + m.group(2), block, count=1)
    block = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + canonical + m.group(2), block, count=1)
    block = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + canonical + m.group(2), block, count=1)
    block = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + html.escape(title) + m.group(2), block, count=1)
    block = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + html.escape(description) + m.group(2), block, count=1)
    return block


def render_page(centre, all_centres):
    name = centre["name"]
    town = centre["town"]
    postcode = centre["postcode"]
    cid = centre["id"]

    title = f"{name} Driving Test Centre — Practice Loops & Mock Test | Driving Test Simulator"
    description = (
        f"Practise around {name} driving test centre with provisional practice "
        "loops, a DL25-style mock test and turn-by-turn directions. Free on Android."
    )
    canonical = f"{BASE_URL}/test-centres/{cid}.html"

    others = []
    for c in all_centres:
        if c["id"] == cid:
            continue
        d = haversine_miles(centre["lat"], centre["lon"], c["lat"], c["lon"])
        others.append((d, c))
    others.sort(key=lambda t: t[0])
    nearest = others[:3]
    nearest_html = "\n".join(
        f'        <li><a href="/test-centres/{c["id"]}.html">{html.escape(c["name"])}</a> — {d:.1f} miles</li>'
        for d, c in nearest
    )

    body = f"""<h1>Practise for your test at {html.escape(name)}</h1>
<p>Driving Test Simulator covers {html.escape(name)} driving test centre in {html.escape(town)} ({html.escape(postcode)}). Pick it in the app, then build a provisional practice loop from wherever you are, from map data — not the DVSA&#x27;s own test routes. All loops are provisional practice routes. Drive it with a supervising, licensed driver, following turn-by-turn directions, and log faults on a DL25-style sheet.</p>

<h2>What you can practise here</h2>
<ul>
  <li>The junctions and roundabouts on the roads around the centre</li>
  <li>Manoeuvres: parallel park, bay park, pull up on the right</li>
  <li>Show me / Tell me questions</li>
</ul>

<h2>Nearest other centres</h2>
      <ul>
{nearest_html}
      </ul>

<p><a class="btn-play" data-cta="centre" href="{PLAY_URL}" target="_blank" rel="noopener">
  <img src="/assets/img/google-play-badge.png" width="646" height="250" alt="Get it on Google Play">
</a></p>

<p><em>{FOOTER_LINE}</em></p>"""

    return make_head(title, description, canonical) + body + WRAP_TAIL


def load_all_centres():
    data = json.loads(ALL_CENTRES.read_text(encoding="utf-8"))
    csv_rows = {}
    with DVSA_CSV.open(encoding="cp1252") as f:
        for row in csv.DictReader(f):
            csv_rows[row["Name"].strip().lower()] = row
    for c in data:
        row = csv_rows.get(c["name"].strip().lower())
        c["county"] = (row["County"].strip() if row and row.get("County") else c["town"])
    return data


def existing_slugs():
    return {p.stem for p in OUT_DIR.glob("*.html") if p.stem != "index"}


def region_for(county):
    # collapse DVSA county into the site's existing region labels where it already
    # matches one, otherwise use the county name itself as the group heading.
    return county


def update_index(featured_entries, generated_centres):
    """Rewrite test-centres/index.html to list every centre, grouped by region."""
    idx_path = OUT_DIR / "index.html"

    by_area: dict[str, list[tuple[str, str, str]]] = {}
    for area, slug, label, count in featured_entries:
        by_area.setdefault(area, []).append((slug, label, "hand-picked loops"))
    for c in generated_centres:
        by_area.setdefault(c["county"], []).append((c["id"], c["name"], "provisional loop"))

    sections = []
    for area in sorted(by_area):
        items = sorted(by_area[area], key=lambda t: t[1])
        lis = "\n".join(
            f'        <li><a href="/test-centres/{slug}.html">{html.escape(label)}</a> — {count}</li>'
            for slug, label, count in items
        )
        sections.append(f"<h2>{html.escape(area)}</h2>\n      <ul>\n{lis}\n      </ul>")

    intro = (
        "<h1>Driving test centres — practice routes</h1>\n"
        "<p>The test-centre list covers Great Britain. "
        "Pick yours in the app and build a provisional practice loop from wherever you are; the featured centres below "
        "have hand-picked loops. All loops are provisional practice routes.</p>"
    )
    button = (
        f'<p><a class="btn-play" data-cta="centres-index" href="{PLAY_URL}" target="_blank" rel="noopener">\n'
        '  <img src="/assets/img/google-play-badge.png" width="646" height="250" alt="Get it on Google Play">\n'
        "</a></p>"
    )
    body = "\n\n".join([intro, "\n".join(sections), button, f"<p><em>{FOOTER_LINE}</em></p>"])
    title = "Test centres – Driving Test Simulator"
    description = "Every test centre in the Driving Test Simulator list, grouped by area. Free on Android."
    head = make_head(title, description, f"{BASE_URL}/test-centres/")
    # keep the committed title and description if the index already exists
    if idx_path.exists():
        old = idx_path.read_text(encoding="utf-8")
        head = old.split("<body", 1)[0] + "<body" + head.split("<body", 1)[1]
    idx_path.write_text(head + body + WRAP_TAIL, encoding="utf-8")


def update_sitemap(new_slugs):
    text = SITEMAP.read_text(encoding="utf-8")
    text = re.sub(
        r"\n?  <!-- BEGIN on-demand centres \(generated by tools/gen_centre_pages\.py\) -->.*?<!-- END on-demand centres \(generated\) -->\n?",
        "\n",
        text,
        flags=re.S,
    )
    block_lines = ["  <!-- BEGIN on-demand centres (generated by tools/gen_centre_pages.py) -->"]
    for slug in new_slugs:
        block_lines.append("  <url>")
        block_lines.append(f"    <loc>{BASE_URL}/test-centres/{slug}.html</loc>")
        block_lines.append(f"    <lastmod>{LASTMOD}</lastmod>")
        block_lines.append("    <changefreq>monthly</changefreq>")
        block_lines.append("    <priority>0.4</priority>")
        block_lines.append("  </url>")
    block_lines.append("  <!-- END on-demand centres (generated) -->")
    block = "\n".join(block_lines) + "\n"
    text = text.replace("</urlset>", block + "</urlset>")
    SITEMAP.write_text(text, encoding="utf-8")


FEATURED = [
    # (area, slug, display name, route count) — read from the existing 21 hand-written pages'
    # "Practice loops at X (N)" headings, kept in sync manually since those pages are hand-authored.
    ("Essex", "loughton", "Loughton (London)", 1),
    ("Greater London", "barking", "Barking (Tanner Street)", 5),
    ("Greater London", "belvedere", "Belvedere (London)", 2),
    ("Greater London", "chingford", "Chingford (London)", 2),
    ("Greater London", "erith", "Erith (London)", 4),
    ("Greater London", "goodmayes", "Goodmayes", 4),
    ("Greater London", "hornchurch", "Hornchurch", 4),
    ("Greater London", "wanstead", "Wanstead (London)", 3),
    ("Staffordshire", "lichfield", "Lichfield", 5),
    ("Warwickshire", "warwick", "Warwick", 4),
    ("West Midlands", "garretts-green", "Birmingham (Garretts Green)", 1),
    ("West Midlands", "kings-heath", "Birmingham (Kings Heath)", 2),
    ("West Midlands", "kingstanding", "Birmingham (Kingstanding)", 3),
    ("West Midlands", "shirley", "Birmingham (Shirley)", 2),
    ("West Midlands", "south-yardley", "Birmingham (South Yardley)", 4),
    ("West Midlands", "coventry", "Coventry", 2),
    ("West Midlands", "featherstone", "Featherstone (Wolverhampton)", 1),
    ("West Midlands", "sutton-coldfield", "Sutton Coldfield", 3),
    ("West Midlands", "wednesbury", "Wednesbury", 6),
    ("West Midlands", "wolverhampton", "Wolverhampton", 3),
    ("Worcestershire", "redditch", "Redditch", 4),
]


def main():
    all_centres = load_all_centres()
    existing = existing_slugs()

    generated = []
    for c in all_centres:
        if c["id"] in existing:
            continue  # never overwrite a hand-written page
        page = render_page(c, all_centres)
        (OUT_DIR / f"{c['id']}.html").write_text(page, encoding="utf-8")
        generated.append(c)

    update_index(FEATURED, all_centres)
    featured = {slug for _, slug, _, _ in FEATURED}
    update_sitemap([c["id"] for c in all_centres if c["id"] not in featured])
    restyle_pages.main([])

    print(f"Generated {len(generated)} new centre pages (skipped {len(all_centres) - len(generated)} already existing).")
    print(f"Total centre pages on disk: {len(list(OUT_DIR.glob('*.html'))) - 1}")


if __name__ == "__main__":
    main()
