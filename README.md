# UVA Index

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Live site](https://img.shields.io/badge/live-uvaindex.org-0f1724.svg)](https://uvaindex.org)
[![No dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](#run-it)

A simple, dependency-free website that estimates **surface UVA irradiance**
(≈315–400 nm, in W/m²) for a location, date/time and live weather conditions.
It's **free and open source** — live at
**[uvaindex.org](https://uvaindex.org)**.

> **UVA is not the UV Index.** Every mainstream weather API serves the
> *erythemally-weighted UV Index*, which is dominated by UVB (~83% UVB / ~17%
> UVA at solar noon). True UVA is the unweighted irradiance over ~315–400 nm and
> reaches roughly **64–66 W/m²** for an overhead sun. No common free API exposes
> pure UVA, so this app **derives** it from radiative-transfer physics plus live
> atmospheric data.

## How it works (hybrid model)

1. **Solar position** — zenith angle and Earth–Sun distance are computed
   in-browser from latitude/longitude and the instant (NOAA solar position
   algorithm — `js/solar.js`).
2. **Clear sky** comes from a **radiative-transfer lookup table**
   (`js/lut.js`): global horizontal UVA (315–400 nm) computed with the DISORT
   multiple-scattering solver for every combination of sun angle, aerosol
   optical depth and surface pressure, interpolated in the browser
   (`js/uva.js`). It accounts for Rayleigh scattering, ozone (300 DU),
   aerosol scattering/absorption and a spherical-Earth air mass from first
   principles — no hand-tuned curve. About 64.5 W/m² for an overhead sun in
   clean air at sea level.
3. **Live factors** from free [Open-Meteo](https://open-meteo.com/) data:
   - **Altitude** — surface pressure feeds the table (~+3%/km in clean air).
   - **Aerosol** — CAMS aerosol optical depth feeds the table.
   - **Surroundings** — reflection off the area around you via the table's
     spherical albedo, `1 / (1 − r·s)`; "Auto" switches to snow from the
     forecast snow depth.
   - **Earth–Sun distance** — `1 / r²`, ±3.3% over the year.
   - **Cloud** — the live UV Index ÷ clear-sky UV Index ratio (fallback: a
     cloud-cover curve).
4. The result is cross-checked against the API's UV Index, which should rise and
   fall together with UVA.

The remaining tunable coefficients live in the `MODEL` block of `js/uva.js`.
The full method — every formula, assumption and the factors deliberately left
out — is written up for end users at `learn/how-uva-index-is-calculated.html`.

### Regenerating the lookup table

`scripts/build_lut.py` builds `js/lut.js` (~2 minutes). It needs a few
dev-only Python packages; the website itself stays dependency-free:

```bash
pip install -r scripts/requirements-lut.txt
python3 scripts/build_lut.py --compare   # rebuild + cross-check vs NREL SPECTRL2
python3 scripts/build_kb.py              # then refresh the service-worker cache
```

The cross-check against SPECTRL2 (an independent, simpler spectral model)
agrees on the direct beam to within 1%; SPECTRL2's approximate diffuse sky
runs lower, as expected.

### Validating against reference data

`scripts/validate.mjs` replays archived Open-Meteo inputs for past dates
through the site's own model code and compares hour by hour with independent
UVA data — NASA POWER's satellite-derived `ALLSKY_SFC_UVA`, or a CSV of ground
measurements (`time,uva`) — reporting bias/RMSE by sun angle and cloudiness,
a clear-sky-only check of the table, and a fit of the cloud coefficients:

```bash
node scripts/validate.mjs --sites scripts/validation-sites.json \
     --start 2025-06-01 --end 2025-06-30
node scripts/validate.mjs --lat 52.1 --lon 5.18 --csv measured.csv \
     --window instant --start 2025-05-01 --end 2025-05-31
```

## Data sources (all free, no API key)

| Need | Source |
|------|--------|
| Place search / coordinates | Open-Meteo Geocoding API |
| Cloud cover, surface pressure, snow depth, elevation | Open-Meteo Forecast API |
| UV Index, aerosol optical depth, ozone | Open-Meteo Air-Quality API |
| Auto location | Browser Geolocation API |
| Place name for GPS coordinates | BigDataCloud reverse geocoding (client API) |

## Files

```
index.html     # UI: location controls, date/time, result + breakdown + chart
               # (opens on a linked place: /?lat=…&lon=…&name=…&tz=…&surface=…)
about.html     # About page: why a UVA Index, why it isn't official, how to use it
widget.html    # "Free widget" page: builder (place, style, theme) + embed code
embed.html     # the embeddable widget itself (iframe; noindex, no analytics)
styles.css     # responsive dark styling (calculator + knowledge base)
js/solar.js    # solar zenith angle + Earth–Sun distance (NOAA algorithm), pure
js/uva.js      # hybrid UVA model + qualitative bands, pure functions
js/lut.js      # GENERATED clear-sky radiative-transfer table (scripts/build_lut.py)
js/tz.js       # IANA timezone helpers (local midnight, DST-length days), pure
js/api.js      # Open-Meteo fetch helpers (multi-day hourly window, merged)
js/forecast.js # model over time: "now", 15-min daily curves, peak + protection window
js/chart.js    # inline SVG chart of one local day of the UVA Index, pure functions
js/app.js      # orchestration: wire UI, fetch, compute, render
js/consent.js  # analytics consent banner (EU/EEA, UK, CH) + Google Analytics loader
js/sw-register.js # registers sw.js; reloads open pages/PWAs onto a new version
js/widget-config.js # widget options: URL parsing/building + embed snippet, pure
js/embed.js    # the widget: fetch, model, render; per-browser 1 h cache
js/widget.js   # the builder on widget.html
js/i18n.js     # interface text for the scripts in every language, pure
tests/         # unit tests (node --test, no dependencies)
learn/         # Knowledge Base: GENERATED educational articles about UVA (see below)
es/ fr/ de/ it/ ja/ zh/  # the site in other languages (see Languages below)
content/       # Knowledge Base source content + site config (see below)
templates/     # HTML/JS/text templates used to generate learn/, sitemap.xml, llms*.txt, sw.js
scripts/       # build_kb.py (Knowledge Base), build_lut.py (clear-sky table),
               # validate.mjs (model vs reference data), i18n_check.py
               # (translations vs their English source)
favicon.svg    # site icon
og-image.svg   # source for the social share image
og-image.png   # 1200x630 Open Graph / Twitter card image (rasterized from the SVG)
robots.txt     # crawler directives + sitemap pointer
sitemap.xml    # GENERATED sitemap (calculator + knowledge-base pages) for search engines
llms.txt       # GENERATED Markdown site map for language models / answer engines (llmstxt.org)
llms-full.txt  # GENERATED full text of About + every English article, as Markdown
```

## Knowledge Base

`learn/` is a static, dependency-free content section that explains UVA in
plain English and supports the calculator's premise. It reuses `styles.css` and
the root service worker (so the articles also work offline).

`learn/*.html`, `learn/index.html`, `learn/tags/*` (and the same under each
`<lang>/learn/`), `sitemap.xml`, `llms.txt`, `llms-full.txt`, `sw.js` and
the primary `<nav>` inside `index.html` and `about.html`
are **generated** by `scripts/build_kb.py` (standard-library Python only, no
new dependency) from source content in `content/learn/*.html` — one file per
article, a small JSON metadata header followed by the article body. This
keeps the shipped site 100% static HTML/CSS/vanilla JS while removing the
manual, error-prone work of keeping the hub listing, sitemap and
service-worker cache in sync as articles are added:

```
content/site.json          # site-wide constants (URL, GA id, tag vocabulary, related-count, ...)
content/learn/_template.html # starting point for a new article
content/learn/<slug>.html    # one file per article: JSON meta header + body HTML
scripts/build_kb.py          # generator: content/ -> learn/, sitemap.xml, llms*.txt, sw.js
scripts/html_to_md.py        # article HTML -> Markdown, for llms-full.txt
```

The pages carrying the primary navigation — `index.html`, `about.html`,
`widget.html` and the generated Knowledge Base hub — share a single source for it,
`templates/_site_nav.tmpl.html`. In the two hand-maintained pages the nav sits
between `<!-- site-nav:start -->` and `<!-- site-nav:end -->` markers that the
generator rewrites; edit the template, not the pages.

Each article's metadata controls its `<head>` (title, description, OG/Twitter
tags), its `Article`/`TechArticle` and `BreadcrumbList` JSON-LD (and
`FAQPage` JSON-LD when `faq` entries are set), which tag pages it appears on
under `learn/tags/`, and its "Keep reading" related links — either
hand-pinned (`related_pins`) or auto-suggested by shared tags.

`llms.txt` follows the [llms.txt](https://llmstxt.org/) proposal: a Markdown
summary of the site for language models and answer engines, with the key
facts behind the UVA Index and every English article with its description.
Its text is in `templates/llms.tmpl.txt` (the key facts are hand-written, so
keep them in step with `js/uva.js`); the article list is generated, grouped
into the sections set by `llms_sections` in `content/site.json` by each
article's first tag. `llms-full.txt` repeats its introduction and then gives
the full text of the About page and every English article, with its FAQ and
sources, as Markdown, so a model can read the whole site in one request. It
copies the About page's `<article class="prose">`, so re-run the build after
editing `about.html` too. Neither file is in the sitemap: they are for
language models, not search results, and crawlers that read them look for
them at the site root.

To add an article, see [Adding a Knowledge Base article](CONTRIBUTING.md#adding-a-knowledge-base-article)
in CONTRIBUTING.md. In short: copy `content/learn/_template.html`, fill it in,
run `python3 scripts/build_kb.py`, and commit the regenerated output —
`.github/workflows/kb-build-check.yml` fails CI if it ever drifts from what
`content/` would produce.

The result view also shows a **five-day UVA forecast** for the location's own
calendar days: the same model is evaluated every 15 minutes (exact sun
position, hourly cloud and aerosol data interpolated between hours), giving
each day's peak, the span when the UVA Index is Moderate (3) or higher, and a
chart of the selected day. To regenerate `og-image.png`
after editing the SVG: `npx sharp-cli -i og-image.svg -o og-image.png resize 1200 630`.

## Languages

The site is published in English (at the root), Spanish (`/es/`), French
(`/fr/`), German (`/de/`), Italian (`/it/`), Japanese (`/ja/`) and Simplified
Chinese (`/zh/`). Every language folder mirrors the root: the same file names,
so `/de/learn/uva-vs-uvb.html` is the German `learn/uva-vs-uvb.html`, and the
pages load the shared `styles.css` and `js/` from one level up.

- **Calculator, About and widget pages** — `<lang>/index.html`, `about.html`
  and `widget.html` are hand-maintained translations of the root pages.
  Their nav and their `hreflang` links (between `<!-- hreflang:start -->` and
  `<!-- hreflang:end -->`) are generated, as for the English pages.
- **Text written by the scripts** (statuses, the forecast, tables, chart,
  widget, consent banner) comes from `js/i18n.js`, picked by the page's
  `<html lang>`; the consent banner keeps its own short table in
  `js/consent.js`. Numbers and weekdays follow the language's conventions via
  `Intl`, and place search asks Open-Meteo for names in that language.
- **Knowledge Base** — a translation of `content/learn/<slug>.html` lives in
  `content/learn/<lang>/<slug>.html` and holds only the translated wording;
  dates, tags, ordering and related links come from the English article.
  `scripts/build_kb.py` generates `<lang>/learn/` from it. Until an article
  is translated, translated articles link to the English one (marked
  `hreflang="en"`) and the language menu sends readers to that language's
  Knowledge Base.
- **Strings for generated pages** (nav, breadcrumbs, hub, tag pages, dates,
  footer) and a glossary of fixed terms for translators are in
  `content/i18n/<lang>.json`; the list of languages is `languages` in
  `content/site.json`.

Every page carries a language menu, `<link rel="alternate" hreflang>` tags for
each language it exists in (plus `x-default` → English), `og:locale` /
`og:locale:alternate` for link previews, and the sitemap lists the alternates
too. The sitemap carries only `<loc>`, `<lastmod>` and the alternates.
Google ignores `<changefreq>` and `<priority>`, so neither is written. A
hand-written page's `<lastmod>` comes from `static_pages` in
`content/site.json`, either as one date or per language
(`{"en": …, "default": …}`). Bump it when the page's content really changes.
There is no automatic redirect by browser language. The
embeddable widget takes `?lang=` and the builder on each language's widget
page sets it, so the widget and its credit line match the host page.

The service worker precaches every language's calculator, About and widget
pages, but only the English Knowledge Base; translated articles are fetched
when visited, to keep the install small.

`python3 scripts/i18n_check.py [lang [slug]]` compares translations with their
English source — same links, citation markers, elements and FAQ count — and
the build refuses any translation that fails it. See
[Translating](CONTRIBUTING.md#translating) for the workflow.

## Embeddable widget

`widget.html` lets any site owner pick a place, a style (card or compact
badge), a theme and the surroundings, preview the live widget and copy a
snippet. The snippet is an `<iframe>` of `embed.html` plus a plain, visible
credit line *outside* the iframe that links to the calculator for that place
(`/?lat=…&lon=…`) — a link inside an iframe counts for the framed page, not
for the host page.

The widget runs the same model as the calculator in the visitor's browser:
it fetches Open-Meteo directly (so requests come from each visitor's own IP),
keeps the response in `localStorage` for up to an hour, recomputes the
reading every five minutes while visible and refetches once the data is an
hour old. It sets no cookies and loads no analytics. `embed.html` is
`noindex, follow` so its many URL variants stay out of search results;
`widget.html` is the page meant to rank.

## Run it

It's a static site — no build step.

```bash
# from the repo root, any static server works, e.g.:
python3 -m http.server 8000
# then open http://localhost:8000
```

Opening `index.html` directly also works in most browsers; a local server
avoids any module/CORS quirks. Deployable as-is to GitHub Pages.

## Tests

The model, timezone, forecast, API and chart modules are pure functions with
unit tests under `tests/`, run by Node's built-in test runner (Node 22+, no
dependencies to install):

```bash
npm test
```

CI runs them on every pull request alongside the Knowledge Base build check.

## Sanity checks

- Clear midday sun → ~45–66 W/m², i.e. a UVA Index of ~7.5–11 ("High" to "Very High"/"Extreme").
- Night → 0 W/m².
- Heavy overcast → sharp drop.
- Higher altitude → higher UVA for the same sun angle.

## Contributing

Contributions are welcome — bug reports, model improvements, content fixes and
UI polish alike. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to get started.
Found a problem? Open an
[issue](https://github.com/mixalisaspr/uvaindex/issues).

## License

Released under the [MIT License](LICENSE). You're free to use, modify and
redistribute it, including for commercial purposes, provided the copyright
notice and license text are retained.

## Disclaimer

Estimated/derived values for informational use only — not medical advice. UVA
has no official index; the qualitative bands here are pragmatic, not standard.
