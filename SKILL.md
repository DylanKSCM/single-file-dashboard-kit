---
name: single-file-dashboard-kit
description: >-
  A design system for self-contained HTML dashboards and reports that open
  straight from disk (file://): brand tokens, light and dark themes, header,
  sticky filter bar, metric cards, KPI tiles, dense sortable tables, status
  pills, progress bars, frosted glass and motion. Use when building, restyling
  or extending a single-file HTML dashboard, scorecard, leaderboard or summary
  report, or when a new page should match one already built with this kit.
---

# Single-file dashboard kit

Everything goes inline in one `.html` file: CSS, JS and data. No external
stylesheets, scripts, fonts or images, because the page is opened from disk and
may be opened offline.

## Build a page

1. In one `<style>` block, paste in this order: `assets/brand.css`,
   `assets/dashboard.css`, `assets/glass-motion.css`.
2. At the end of `<body>`, paste `assets/motion.js` into a `<script>`, render the
   page, then call `DashMotion.init()` once.
3. Copy structure from `demo/template.html`. It is a complete working page.
4. Check light **and** dark before calling it done.

To restyle a page that already exists, use the injector instead of pasting:
`python skin/dashboard_skin.py --preview SRC OUT [ADAPTER]`. Pages with their own
class names need an adapter; see the two examples in `skin/adapters/`.

## Page order

`.ctr` wrapper, then `.hdr` header, `.fbar` sticky filters with Reset, `.stit`
section titles, `.c4g` core cards, `.kg` KPI tiles, then tables.

| Class | What it is |
|---|---|
| `.cd` | card; add `.tw` for a scrolling table box, `.lift` for a hover lift |
| `.c4g` > `.cd.cc` | core metric: `.cl` label, `.cv` value, `.cg` sub-line, `.cd2` detail |
| `.kg` > `.cd.kc.kg1`..`.kg4` | KPI tile: `.kl` label, `.kv` value, `.ks` sub; kg1-4 are tile groups, not status |
| `td.nc`, `td.ar`, `.tr-tot` | name column, numeric column, total row |
| `.pg2` `.pa2` `.pr2` | status pill: green, amber, red |
| `.pb` > `.pf.pg` `.pa` `.pr` | progress track and fill, same three bands |
| `.z-flag` | red chip for a zero worth noticing |
| `.tbl-search`, `.ts-count` | search box and live count |

## Colour rules

- Brand colours come from the `--brand*` tokens in `brand.css` only. Never
  hard-code a brand hex anywhere else.
- Green, amber and red mean at goal, close, behind. Never use them as decoration,
  and never tint a status bar with the brand.
- Put `data-theme="dark"` on `<html>`. Any new hard-coded colour needs a dark
  version.
- After changing tokens, run `python checks/check.py` (it tests text contrast).

## Motion rules

- Change views with `DashMotion.swap(container, html, dir, after)`.
- Filter, sort, search and data refresh re-render **instantly** with plain
  `innerHTML`. No entrance animation there: it makes repeat use feel slow.
- `data-count="602"` counts up (`data-prefix`, `data-suffix`, `data-dec`).
  `<div class="pf pg" style="width:83%" data-w="83">` fills. A bare `data-type` on
  a heading types itself in. `data-ink` on a button group gives the sliding
  highlight under its `.active` or `.on` child.
- Animate only `transform`, `opacity`, `filter`, `clip-path`.
- Reduced-motion settings are honoured already. Do not bypass them.

## Performance rules for heavy pages

- Container width is a fixed `px` `max-width`. Never `clamp()` with `vw`.
- Grids use fixed column counts with `@media` steps. Never `auto-fit`.
- Blur goes on containers only, never on rows or cells.
- Tables scroll inside `.tw`, not down the whole page.
- Many MB or thousands of rows: put `class="dash-lite"` on `<html>`.
- A pinned bar is either blurred or fully opaque. See-through without blur lets
  rows show through the filters.
- A pop-up opened inside a glass card can land behind the next card, because each
  glass card is its own layer. Lift the open card:
  `.card.open{position:relative;z-index:70}`.

## Changing a page people already use

- Keep every control, filter, chart, table and column where users expect it.
  Add around them; do not move or replace them without asking the owner.
- Overwrite a shared file in place (`write_in_place` in the injector). Do not write
  a temp file and rename it over the live one, and do not rename the live file to
  make a backup.
- Compare text, control counts and console errors before and after.
