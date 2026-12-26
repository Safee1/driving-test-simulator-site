# driving-test-simulator.co.uk

The public marketing site for **Driving Test Simulator**, a free UK mock driving
test app for Android, made by RDS HUB LTD.

> **This repository is the single source of truth for the live website.**
> Whatever is on `main` is what is served at
> <https://driving-test-simulator.co.uk>. There is no CMS, no build step and no
> staging copy — if it disagrees with a document elsewhere, this repo is right.

---

## Deploying

GitHub Pages serves `main` directly.

```bash
git add -A
git commit -m "your message"
git push origin main
```

That is the whole deploy. Pages usually reflects the change within a minute.

### ⚠️ Never delete `CNAME`

`CNAME` contains the custom domain. GitHub Pages rewrites the repository's
Pages settings from that file on every deploy — **if it disappears from a
commit, the custom domain is unset and the site goes down at
driving-test-simulator.co.uk.** Do not remove it, rename it, or add it to
`.gitignore`. If you ever do, restore it and push again.

`.nojekyll` is also required: it stops Pages running the files through Jekyll,
which would otherwise ignore directories beginning with an underscore and can
interfere with asset paths.

---

## Layout

```
index.html              Home page
privacy.html            Privacy policy (includes the website cookies section)
terms.html              Terms of Service
delete-account.html     Account deletion instructions (Play Store requirement)
404.html                Styled not-found page, noindex
assets/site.css         Shared styling. Design tokens live at the top.
assets/home.css, .js    Home page only
assets/pages.css        Every other page
assets/site.js          Consent banner, consent-gated analytics, centre search
test-centres/           One page per centre, plus the index
guides/                 Learner guides, edited by hand. Facts and dates: guides/_sources.md.
                        Header, footer and cookie box are copies of index.html's; restyle_pages.py
                        does not touch this folder, so copy changes across.
assets/fonts/           Self-hosted Bricolage Grotesque + Manrope (OFL), loaded by site.css
assets/img/             Generated images — do not hand-edit
tools/restyle_pages.py  Gives every page except index.html the shared design
tools/build_home_art.py Redraws the home page artwork
tools/make-assets.py    Regenerates everything under assets/img/ and the favicons
robots.txt, sitemap.xml, CNAME, .nojekyll
```

---

## Changing the inner pages

Do not hand-edit layout in the 339 inner pages. Edit `tools/restyle_pages.py`
(markup) or `assets/pages.css` (styling), then run:

    python tools/restyle_pages.py

Header, footer and cookie box are copied from `index.html`, so change them
there and run the script. It is safe to run twice, and it stops if the words
on a legal page would change.

Warning: a full run of `tools/build_centre_pages.py` overwrites the complete
centre index with only the 21 featured centres.

---

## Regenerating images

Screenshots, the social card, the favicon set, the wheel logo and the Google
Play badge are all produced by one script. Sources live outside this repo (in
OneDrive) and are **read-only** — the script never writes back to them.

```bash
pip install pillow
python tools/make-assets.py
```

It is idempotent, so re-running it is safe. Outputs and their budgets:

| Output | Notes |
| --- | --- |
| `assets/img/shots/<name>-{480,960}.webp` | Responsive screenshots, ≤50 KB / ≤140 KB |
| `assets/img/shots/<name>-480.png` | Fallback for the `<picture>` element |
| `assets/img/og-image.png` | 1200×630 social card |
| `assets/img/logo-wheel.svg` | Standalone wheel mark |
| `assets/img/google-play-badge.png` | Downloaded from Google, **unaltered** |
| `favicon.ico`, `favicon-{16,32}.png`, `apple-touch-icon.png`, `icon-{192,512}.png` | Repo root |

If the Play badge download fails, the script writes
`assets/img/google-play-badge.MISSING.txt` explaining what to do. Google's brand
guidelines forbid recolouring, cropping or redrawing that asset.

Screenshots are used **as captured** — they are deliberately not retouched.

---

## Analytics and consent

Nothing Google-owned loads until a visitor presses **Accept**.

- Every page carries an inline Consent Mode v2 snippet in `<head>` that denies
  all storage before any other script runs.
- The choice is stored in `localStorage` under `dts-consent` (not a cookie).
- **Cookie settings** in the footer clears the record and reopens the banner.

### ⚠️ Measurement IDs are still placeholders

The three constants at the top of `assets/site.js` are placeholders:

```js
var GA4_ID    = 'G-XXXXXXXXXX';
var ADS_ID    = 'AW-XXXXXXXXXX';
var ADS_LABEL = 'XXXXXXXX';
```

While they contain `X`s, a **placeholder guard** means no Google tag is injected
even when a visitor accepts, and a single console warning explains why. Replace
all three with the real values to switch measurement on. Nothing else needs to
change.

---

## Map tiles (`t/`, `t2/`)

The app downloads its in-car/phone map tiles from this site (`t2/` is the
current set, `t/` the previous one). Together they are ~360 MB on disk and
`.git` is ~200 MB. GitHub Pages has a soft 1 GB site limit and a soft
100 GB/month bandwidth limit, so check both before adding a third tile set,
and delete `t/` once no shipped build reads it.

## iOS

The iPhone build is on TestFlight only. `support.html` carries a comment
marking the line to flip when the App Store release is live; the home-page
FAQ "Can I get it on iPhone?" is the other place.

---

## Content rules

These are not stylistic preferences — they are compliance and store-listing
constraints:

- The public name is **Driving Test Simulator** everywhere. The old internal
  codename must not appear in site copy or metadata.
- Android only in public. No iOS, App Store, TestFlight, CarPlay or Android
  Auto references, other than the FAQ line "Android only right now".
- The app is 100% free: no ads, no subscription, no in-app purchases. No
  pricing language anywhere.
- The DVSA disclaimer must stay prominent — hero trust line, "The honest bit"
  and the footer. Never claim the app is official, endorsed, or a guarantee of
  any result.
- Routes are **desk-checked, not road-driven**, and that caveat travels with
  every mention of route coverage.
- Instructor badges get an **ADI/PDI badge check** (a person looks at it) —
  never "verified instructor profiles".

---

## Contact

info@rds-hub-ltd.co.uk · RDS HUB LTD, company no. 16285288,
6 Exeter Place, Walsall, WS2 9UQ, England &amp; Wales.
