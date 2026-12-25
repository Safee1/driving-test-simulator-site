#!/usr/bin/env python3
"""Keep the search-engine parts of the site in step with the pages themselves.

Only ever edits <head> tags and sitemap <lastmod> values; visible page text is
never changed. Safe to re-run: a second run changes nothing.

  home page      FAQPage JSON-LD rebuilt from the visible FAQ
  centre pages   title and description naming the app, breadcrumb JSON-LD
  sitemap.xml    <lastmod> set to the --date given, for pages changed by the run
                 or named with --touched

Usage: python tools/seo_pages.py --date YYYY-MM-DD [--check] [--touched all]
"""
import argparse, html, json, re, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SITE = "https://driving-test-simulator.co.uk/"
FAQ_START, FAQ_END = "<!-- seo:faq -->", "<!-- /seo:faq -->"
APP = "Driving Test Simulator"
# Longest first; the first that fits is used. The app is always named, so a centre
# page cannot be taken for the test centre's own page in search results.
TITLE_TOPICS = ["Mock Driving Test Practice", "Mock Test Practice", "Practice"]
# Two names are too long for any title under 65 characters, so the title uses a short form.
TITLE_NAMES = {"Leighton Buzzard (Stanbridge Road)": "Leighton Buzzard",
               "Stoke on Trent (Newcastle under Lyme)": "Newcastle under Lyme"}
DESC_TAILS = ["Provisional practice loops and a DL25-style mock test. Free on Android.",
              "Provisional practice loops and a DL25-style mock test.",
              "Provisional practice loops, DL25-style marking.",
              "Provisional practice loops on Android."]
CRUMB_START, CRUMB_END = "<!-- seo:breadcrumb -->", "<!-- /seo:breadcrumb -->"


def read(p):
    return p.read_bytes().decode("utf-8").replace("\r\n", "\n")


def write(p, text):
    p.write_bytes(text.encode("utf-8"))


def plain(fragment):
    fragment = re.sub(r"<svg.*?</svg>", "", fragment, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def one(pattern, text, what):
    found = re.findall(pattern, text, flags=re.S)
    if len(found) != 1:
        raise SystemExit(f"seo_pages: expected one {what}, found {len(found)}. Stopped.")
    return found[0]


def put_block(page, start, end, data):
    body = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    block = f'{start}\n<script type="application/ld+json">\n{body}\n</script>\n{end}\n'
    page = re.sub(re.escape(start) + r".*?" + re.escape(end) + r"\n", "", page, flags=re.S)
    return page.replace("</head>", block + "</head>", 1)


def set_meta(page, attr, key, value):
    pat = rf'(<meta {attr}="{re.escape(key)}" content=")[^"]*(">)'
    one(pat, page, key)
    return re.sub(pat, lambda m: m[1] + html.escape(value) + m[2], page)


def home(page):
    faq = one(r'<div class="faq">(.*?)\n      </div>\n', page, "FAQ block")
    items = re.findall(r"<summary>(.*?)</summary>\s*<div class=\"answer\">(.*?)</div>", faq, flags=re.S)
    if not items or len(items) != faq.count("<details"):
        raise SystemExit("seo_pages: could not read every FAQ item. Stopped.")
    return put_block(page, FAQ_START, FAQ_END, {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": plain(q),
                        "acceptedAnswer": {"@type": "Answer", "text": " ".join(
                            plain(x) for x in re.findall(r"<p>(.*?)</p>", a, flags=re.S))}}
                       for q, a in items]})


def fit(options, limit, hard, slug):
    text = next((o for o in options if len(o) <= limit), min(options, key=len))
    if len(text) > hard:
        raise SystemExit(f"seo_pages: {slug}: {len(text)} characters, over {hard}. Stopped: {text}")
    return text


def centre(page, slug):
    name = plain(one(r"<h1[^>]*>(.*?)</h1>", page, f"h1 in {slug}"))
    lead = "Practise for your test at "
    if not name.startswith(lead):
        raise SystemExit(f"seo_pages: unexpected heading in {slug}. Stopped.")
    name = name[len(lead):].replace(" )", ")")
    intro = plain(one(r'<div class="sign board">(.*?)</div>', page, f"board in {slug}"))
    code = re.search(r"\(([A-Z]{1,2}\d[A-Z\d]? \d[A-Z]{2})\)", intro)
    where = f" ({code[1]})" if code else ""
    title = fit([f"{TITLE_NAMES.get(name, name)} {t} | {APP}" for t in TITLE_TOPICS], 60, 65, slug)
    # Say whose page this is first: the app's, not the test centre's or the DVSA's.
    desc = fit([f"Practise for {name}{w} in the {APP} app, not the test centre or the DVSA. {t}"
                for t in DESC_TAILS for w in ([where, ""] if where else [""])], 160, 160, slug)
    one(r"<title>(.*?)</title>", page, "title")
    page = re.sub(r"<title>.*?</title>", lambda m: f"<title>{html.escape(title)}</title>", page, flags=re.S)
    page = set_meta(page, "property", "og:title", title)
    page = set_meta(page, "name", "description", desc)
    page = set_meta(page, "property", "og:description", desc)
    crumbs = [("Home", SITE), ("Test centres", SITE + "test-centres/"),
              (name, f"{SITE}test-centres/{slug}.html")]
    return put_block(page, CRUMB_START, CRUMB_END, {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u}
                            for i, (n, u) in enumerate(crumbs, 1)]})


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", required=True)
    ap.add_argument("--check", action="store_true", help="report only")
    ap.add_argument("--touched", choices=["all"], help="stamp every page in the sitemap")
    a = ap.parse_args()
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", a.date):
        raise SystemExit("seo_pages: --date must be YYYY-MM-DD")
    new, seen = {}, {}
    for p in [REPO / "index.html", *sorted((REPO / "test-centres").glob("*.html"))]:
        if p.name == "index.html" and p.parent != REPO:
            continue
        old = read(p)
        text = home(old) if p.parent == REPO else centre(old, p.stem)
        if p.parent != REPO:
            for tag in (r"<title>(.*?)</title>", r'<meta name="description" content="([^"]*)"'):
                value = one(tag, text, f"title or description in {p.stem}")
                if value in seen:
                    raise SystemExit(f"seo_pages: {p.stem} and {seen[value]} share: {value}. Stopped.")
                seen[value] = p.stem
        if text != old:
            new[p] = text
    urls = {SITE + ("" if p.parent == REPO else f"test-centres/{p.name}") for p in new}
    sm_path = REPO / "sitemap.xml"
    sm = read(sm_path)

    def stamp(m):
        return m[1] + (a.date if a.touched or m[2] in urls else m[4]) + m[5]
    sm_new = re.sub(r"(<loc>(.*?)</loc>(\s*)<lastmod>)(.*?)(</lastmod>)", stamp, sm)
    if sm_new != sm:
        new[sm_path] = sm_new
    if not a.check:
        for p, text in new.items():
            write(p, text)
    print(f"seo_pages: {len(new)} files {'would change' if a.check else 'changed'}.")


if __name__ == "__main__":
    sys.exit(main())
