#!/usr/bin/env python3
"""
restyle_pages.py: give every page except index.html the shared "next exit"
design. Standard library only. Works on the committed HTML and is idempotent:
it reads the facts out of whatever layout a page has now and writes them out
again, so a second run changes nothing.

Header, footer and cookie box are copied from index.html (the one source).

    python tools/restyle_pages.py              # rewrite pages
    python tools/restyle_pages.py --check      # report what would change
    python tools/restyle_pages.py --only barking
"""
from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CENTRES = REPO / "test-centres"
LEGAL = ("privacy", "terms", "delete-account")
PLAIN = ("support",) + LEGAL


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def grab(pattern: str, text: str, what: str) -> str:
    m = re.search(pattern, text, re.S)
    if not m:
        raise SystemExit(f"restyle_pages: could not find {what}")
    return m.group(1)


def plain(fragment: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", "", fragment).split())


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.links: list[str] = []

    def handle_data(self, data):
        self.out.append(data)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs).get("href", ""))


def fingerprint(fragment: str):
    p = _Text()
    p.feed(fragment)
    return "".join("".join(p.out).split()), p.links


# ---------------------------------------------------------------- shared parts

def shared():
    index = read(REPO / "index.html")
    header = grab(r'(<header class="site-header">.*?</header>)', index, "header")
    header = header.replace('href="#', 'href="/#').replace(' aria-current="page"', "")
    footer = grab(r'(<footer class="footer">.*?</aside>)', index, "footer")
    return header, footer


PRELOADS = (
    '<link rel="preload" href="/assets/fonts/bricolage-latin.woff2" as="font" type="font/woff2" crossorigin>\n'
    '<link rel="preload" href="/assets/fonts/manrope-latin.woff2" as="font" type="font/woff2" crossorigin>\n'
    '<link rel="stylesheet" href="/assets/site.css">\n'
    '<link rel="stylesheet" href="/assets/pages.css">'
)
THEME = (
    '<meta name="theme-color" content="#F3F1EA" media="(prefers-color-scheme: light)">\n'
    '<meta name="theme-color" content="#101316" media="(prefers-color-scheme: dark)">'
)


def fix_head(page: str) -> str:
    head, sep, rest = page.partition("</head>")
    head = re.sub(r'<link[^>]+fonts\.(?:googleapis|gstatic)\.com[^>]*>\n?', "", head)
    head = re.sub(r'<link rel="preload" href="/assets/fonts/[^>]*>\n?', "", head)
    head = re.sub(r'<link rel="stylesheet" href="/assets/pages\.css">\n?', "", head)
    head = re.sub(r'(?:<meta name="theme-color"[^>]*>\n?)+', lambda m: THEME + "\n", head, count=1)
    head = head.replace('<link rel="stylesheet" href="/assets/site.css">', PRELOADS, 1)
    return head + sep + rest


def frame(page: str, body_class: str, main: str, current: str | None) -> str:
    header, footer = shared()
    if current:
        header = header.replace('<a href="/test-centres/">', f'<a href="/test-centres/" aria-current="{current}">')
    page = fix_head(page)
    page = re.sub(r"<body[^>]*>", f'<body class="{body_class}">', page, count=1)
    page = re.sub(r'<header class="site-header">.*?</header>', lambda m: header, page, count=1, flags=re.S)
    page = re.sub(r"<main id=\"main\">.*?</main>", lambda m: f'<main id="main">\n{main}\n</main>', page, count=1, flags=re.S)
    page = re.sub(r'<footer class="footer">.*?</aside>', lambda m: footer, page, count=1, flags=re.S)
    return page


def pagehead(inner: str) -> str:
    """The title, set on a green direction sign standing on a verge."""
    return (
        '<div class="pagehead">\n'
        '<div class="wrap">\n'
        f'<div class="sign board">\n{inner}\n</div>\n'
        '</div>\n'
        '<div class="roadside" aria-hidden="true"><span class="road"></span></div>\n'
        '</div>'
    )


# ---------------------------------------------------------------- facts

def title_and_intro(article: str):
    h1 = grab(r"(<h1[^>]*>.*?</h1>)", article, "h1")
    after = article.split(h1, 1)[1]
    m = re.match(r"\s*(?:<!--.*?-->\s*)?(<p[^>]*>.*?</p>)", after, re.S)
    if not m:
        raise SystemExit("restyle_pages: no paragraph after h1")
    return h1, m.group(1)


def list_after(article: str, heading: str):
    """(heading html, [li inner html]) for the <ul> following a matching h2."""
    m = re.search(rf"<h2[^>]*>({heading})</h2>.*?<ul[^>]*>(.*?)</ul>", article, re.S)
    if not m:
        return None, []
    return m.group(1), re.findall(r"<li[^>]*>(.*?)</li>", m.group(2), re.S)


def play_button(article: str) -> str:
    return grab(r'(<a class="btn-play".*?</a>)', article, "Play button")


def fine_print(article: str) -> str:
    return grab(r"<em>(Practice loops are provisional.*?)</em>", article, "disclaimer")


# ---------------------------------------------------------------- pages

PHONE = (
    '<div class="phone centre-phone">\n'
    '<picture>\n'
    '<source type="image/webp" srcset="/assets/img/shots/practice-nav-480.webp 480w, /assets/img/shots/practice-nav-960.webp 960w" sizes="240px">\n'
    '<img src="/assets/img/shots/practice-nav-480.png" width="480" height="1040" loading="lazy" decoding="async" alt="">\n'
    '</picture>\n'
    '</div>'
)


def centre_page(page: str) -> str:
    art = grab(r"(<article\b.*?</article>)", page, "article")
    h1, intro = title_and_intro(art)
    head2, practise = list_after(art, "What you can practise here")
    loops_head, loops = list_after(art, r"Practice loops at [^<]*")
    near_head, near = list_after(art, "Nearest other centres")
    if not practise or not near:
        raise SystemExit("restyle_pages: centre page is missing a list")

    main = [f'<article class="centre">', pagehead(f"{h1}\n{intro}"), '<div class="wrap centre-grid">', '<div class="centre-main">']
    main.append(f"<h2>{head2}</h2>\n<ul class=\"ruled\">")
    main += [f"<li>{li.strip()}</li>" for li in practise]
    main.append("</ul>")

    if loops:
        main.append(f'<h2>{loops_head}</h2>\n<ul class="ruled loops">')
        for li in loops:
            text = plain(li)
            m = re.match(r"Route (\w+)\s*[—–-]\s*(.+)$", text)
            if m:
                main.append(
                    f'<li><span class="route-no tnum"><span class="visually-hidden">Route </span>{m[1]}</span>'
                    f'<span class="visually-hidden"> — </span><span>{m[2]}</span></li>'
                )
            else:
                main.append(f"<li><span>{text}</span></li>")
        main.append("</ul>")

    main.append(f'<p class="cta-row">{play_button(art)}</p>')
    main.append("</div>")

    main.append('<aside class="centre-side" aria-labelledby="near-h">')
    main.append(f'<div class="sign dirsign">\n<h2 id="near-h">{near_head}</h2>\n<ul>')
    for li in near:
        href = grab(r'href="([^"]+)"', li, "nearest link")
        m = re.match(r"(.*?)\s*(?:—\s*)?([\d.]+) miles$", plain(li))
        if not m:
            raise SystemExit(f"restyle_pages: cannot read distance in {li}")
        main.append(f'<li><a href="{href}"><span>{m[1]}</span> <span class="miles tnum">{m[2]} miles</span></a></li>')
    main.append("</ul>\n</div>")
    main.append('<p class="note">Distances are straight-line.</p>')
    main.append(PHONE)
    main.append("</aside>")
    main.append(f'<p class="fineprint"><em>{fine_print(art)}</em></p>')
    main.append("</div>\n</article>")
    return frame(page, "page page-centre", "\n".join(main), "true")


def centres_index(page: str) -> str:
    art = grab(r"(<article\b.*?</article>)", page, "article")
    h1, intro = title_and_intro(art)
    counties = []
    for name, body in re.findall(r"<h2[^>]*>(.*?)</h2>\s*<ul[^>]*>(.*?)</ul>", art, re.S):
        items: dict[str, tuple[str, str]] = {}
        for li in re.findall(r"<li[^>]*>(.*?)</li>", body, re.S):
            href = grab(r'href="([^"]+)"', li, "centre link")
            label = grab(r"<a[^>]*>(.*?)</a>", li, "centre name").strip()
            tag = plain(li.split("</a>", 1)[1]).lstrip("—–- ").strip()
            # one row per page; the hand-picked entry wins over a duplicate
            if href not in items or "hand-picked" in tag:
                items[href] = (label, tag)
        counties.append((name.title() if name.isupper() else name, items))
    counties.sort(key=lambda c: c[0].lower())

    main = [f'<article class="centres">', pagehead(f"{h1}\n{intro}"), '<div class="wrap">',
            '<div class="search index-search js-only" data-centre-search></div>']
    letters = []
    for name, _ in counties:
        if name[0].upper() not in letters:
            letters.append(name[0].upper())
    main.append('<nav class="az" aria-label="Jump to county by first letter">\n<ul>')
    main += [f'<li><a href="#az-{c.lower()}">{c}</a></li>' for c in letters]
    main.append('</ul>\n</nav>\n<div class="counties">')
    seen = set()
    for name, items in counties:
        first = name[0].upper()
        anchor = "" if first in seen else f' id="az-{first.lower()}"'
        seen.add(first)
        main.append(f'<section class="county"{anchor}>\n<h2>{name}</h2>\n<ul>')
        for href, (label, tag) in items.items():
            cls = ' class="picked"' if "hand-picked" in tag else ""
            main.append(f'<li{cls}><a href="{href}">{label}</a> <span class="tag">{tag}</span></li>')
        main.append("</ul>\n</section>")
    main.append("</div>")
    main.append(f'<p class="cta-row">{play_button(art)}</p>')
    main.append(f'<p class="fineprint"><em>{fine_print(art)}</em></p>')
    main.append("</div>\n</article>")
    return frame(page, "page page-index", "\n".join(main), "page")


def plain_page(page: str, slug: str) -> str:
    """Support and the legal pages: wrappers only, never a change of words."""
    art = grab(r"(<article\b.*?</article>)", page, "article")
    body = grab(r"<article[^>]*>(.*)</article>", art, "article body")
    if 'doc-column">' in body:
        head = grab(r'<div class="sign board">\n(.*?)\n</div>\n</div>\n<div class="roadside"', body, "title board")
        rest = grab(r'<div class="wrap doc-column">\n(.*)\n</div>\s*$', body, "column")
    else:
        h1, intro = title_and_intro(body)
        head_end = body.index(intro) + len(intro)
        head = body[:head_end].strip()
        rest = body[head_end:].strip()
    new = f'<article class="prose doc">\n{pagehead(head)}\n<div class="wrap doc-column">\n{rest}\n</div>\n</article>'
    if fingerprint(new) != fingerprint(art):
        raise SystemExit(f"restyle_pages: {slug}: article text or links would change. Stopped.")
    return frame(page, f"page page-{slug}", new, None)


DEAD_END = (
    '<svg class="deadend" viewBox="0 0 240 240" aria-hidden="true" focusable="false">\n'
    '<path class="stem" d="M120 214V70"/>\n'
    '<path class="bar" d="M62 58H178"/>\n'
    '<path class="way" pathLength="1" d="M120 214V92"/>\n'
    '</svg>'
)


def not_found(page: str) -> str:
    main_old = grab(r'<main id="main">(.*?)</main>', page, "main")
    h1 = grab(r"(<h1[^>]*>.*?</h1>)", main_old, "h1")
    text = grab(r"</h1>\s*(<p>.*?</p>)", main_old, "text")
    home = grab(r'(<a class="btn" href="/">.*?</a>)', main_old, "home button")
    main = (
        '<section class="wrap lost" aria-labelledby="e-h">\n'
        f'<div class="sign deadsign">\n{DEAD_END}\n</div>\n'
        '<div class="lost-text">\n'
        '<p class="error-code tnum" aria-hidden="true">404</p>\n'
        f'{h1}\n{text}\n'
        f'<div class="cta-row">\n{home}\n{play_button(main_old)}\n</div>\n'
        '</div>\n</section>'
    )
    return frame(page, "page page-404", main, None)


# ---------------------------------------------------------------- horizon art

def horizon() -> str:
    """The hero's hills and hedgerow, cut out as a strip for the inner boards."""
    index = read(REPO / "index.html")
    scene = grab(r"<!-- art:scene -->(.*?)<!-- /art:scene -->", index, "hero art")
    far = grab(r'(<g class="sc-far">.*?</g>)', scene, "far hills")
    mid = grab(r'(<g class="sc-mid">.*?</g>)', scene, "mid hills")
    hedge = grab(r'(<path class="sc-hedge"[^>]*/>)', scene, "hedge")
    style = (
        "<style>.sc-far{fill:#A9BDBF}.sc-mid{fill:#7FA08F}.sc-field{fill:#93B09A}.sc-hedge{fill:#2F6350}"
        "path.v{fill:#3F7A5F}"
        "@media (prefers-color-scheme:dark){.sc-far{fill:#1A262C}.sc-mid{fill:#15282A}.sc-field{fill:#1A3230}"
        ".sc-hedge{fill:#0A1613}path.v{fill:#0E2A20}}</style>"
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 370 1600 230" width="1600" height="230">'
        f"{style}{far}{mid}{hedge}<g transform=\"translate(-330 0)\">{hedge}</g><path class=\"v\" d=\"M-80 566H1680V620H-80z\"/></svg>\n"
    )


# ---------------------------------------------------------------- run

def build(path: Path) -> str:
    page = read(path)
    rel = path.relative_to(REPO).as_posix()
    if rel == "test-centres/index.html":
        return centres_index(page)
    if rel.startswith("test-centres/"):
        return centre_page(page)
    if rel == "404.html":
        return not_found(page)
    return plain_page(page, path.stem)


def targets():
    yield from (REPO / f"{n}.html" for n in PLAIN)
    yield REPO / "404.html"
    yield from sorted(CENTRES.glob("*.html"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--check", action="store_true", help="report only")
    ap.add_argument("--only", metavar="SLUG", help="one page, e.g. barking or privacy")
    args = ap.parse_args(argv)

    changed, total = [], 0
    for path in targets():
        if args.only and path.stem != args.only:
            continue
        total += 1
        new = build(path)
        if new != read(path):
            changed.append(path)
            if not args.check:
                path.write_text(new, encoding="utf-8", newline="\n")

    art, out = REPO / "assets" / "img" / "horizon.svg", horizon()
    if not art.exists() or read(art) != out:
        changed.append(art)
        if not args.check:
            art.write_text(out, encoding="utf-8", newline="\n")

    verb = "would change" if args.check else "changed"
    print(f"restyle_pages: {total} pages read, {len(changed)} files {verb}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
