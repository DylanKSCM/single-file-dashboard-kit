# Single-File Dashboard Kit

**Build an HTML dashboard that is one file: double-click it, email it or drop it in a shared folder, and it looks and works like a finished product. No server, no install, no internet connection.**

**[Try the live demo](https://dylankscm.github.io/single-file-dashboard-kit/demo/dashboard.html)** (made-up data)

![Demo dashboard, light theme](screenshots/dashboard-light.png)

## The problem

Many teams run on reports that a script writes out and someone shares as a file. A web app is often more than they need or are allowed to host, and a plain HTML table is hard to read and gets ignored. Each new report also tends to get its own look, so people relearn where things are every time.

This kit gives those files one shared design. It is for analysts, operations people and developers who build self-contained HTML reports, in any industry. You need basic HTML; the Python parts use only the standard library.

## What it does

- **Ready-made parts:** header, sticky filter bar, metric cards, KPI tiles, dense tables with a sticky header and total row, status pills, progress bars, light and dark themes.
- **One place to rebrand:** every accent, hover, shadow, focus ring and background glow follows the colours in `assets/brand.css`.
- **Status colours that stay put:** green, amber and red always mean at goal, close and behind, whatever your brand is.
- **Motion with rules:** changing views blurs through, numbers count up, the active button's highlight stretches to its new spot. Filtering, sorting and searching are instant on purpose. People who ask their system for reduced motion get none.
- **An injector:** a Python step that adds the look to an HTML report you already have, without rewriting it.

| Dark theme | Regions view |
|---|---|
| ![Dark theme](screenshots/dashboard-dark.png) | ![Regions view](screenshots/regions-view.png) |

## Quick start

See it first: open `demo/dashboard.html` in a browser. The retailer and all figures are made up.

To build your own page:

1. Put these inside one `<style>` tag, in this order: `assets/brand.css`, `assets/dashboard.css`, `assets/glass-motion.css`.
2. Put `assets/motion.js` inside a `<script>` tag at the end of the page, then call `DashMotion.init()` after your content is on the page.
3. Copy the structure you need from `demo/template.html`.

Or let a script do the pasting. `demo/build_demo.py` shows how: it fills the template with the CSS, the JavaScript and the data, and writes one file.

```
python demo/build_demo.py        rebuild the demo pages
python checks/check.py           fast checks, no browser needed
```

## How to rebrand

Edit `assets/brand.css`. There are six colours for light and five for dark:

| Token | Used for |
|---|---|
| `--brand` | Active buttons, highlights, chart bars |
| `--brand-dark`, `--brand-mid` | Header, table headings |
| `--brand-soft` | Row hover, total row |
| `--brand-text` | Brand-coloured text and focus rings |
| `--brand-accent` | Second colour in the background light |

Then run `demo/build_demo.py` and `checks/check.py`. The check fails if your colours make text hard to read (below 4.5:1 contrast) in either theme.

## The injector

`skin/dashboard_skin.py` takes a finished HTML page and adds the glass and motion layer.

| Before | After |
|---|---|
| ![Plain page](screenshots/plain-before.png) | ![Same page after the injector](screenshots/plain-after.png) |

```
python skin/dashboard_skin.py --preview report.html styled.html     write a styled copy
python skin/dashboard_skin.py report.html                           style the file itself
python skin/dashboard_skin.py --adapter my-report report.html       with an adapter
python skin/dashboard_skin.py --check report.html                   report only
```

From Python: `html = dashboard_skin.skin(html)` just before you save the page.

- **Safe to repeat.** Running it again replaces the earlier block, so a page never collects two.
- **Safe to fail.** If it can't handle something, it returns the page unchanged.
- **Opt out** with `<meta name="dashboard-skin" content="off">` in the page's head.
- **Pages over 8 MB** switch to a lighter look with no blur.
- **Saves in place.** It overwrites the same file rather than swapping in a new one, because some cloud-sync tools treat a swapped file as new and break links people already have.

A page that uses this kit's class names needs nothing else. A page with its own names needs a small CSS file called an **adapter** that says which blocks to style. `skin/adapters/` has two examples for the page above: a basic one, and one for big pages that waits for the page to load before the entrance plays.

## Performance rules

These matter once a page is many megabytes or has thousands of rows:

- **Fixed maximum width in pixels, fixed column counts.** Fluid sizing (`clamp()` with `vw`, `auto-fit` grids) is recalculated at every zoom step, and on very heavy pages that has crashed the browser tab.
- **Blur on containers only.** Never on table rows or cells.
- **Instant updates.** Filters, sorts and searches redraw with no animation.
- **Tables scroll in their own box** instead of making the page endlessly tall.
- **Pinned bars are blurred or solid.** See-through without blur, the rows underneath make the filters unreadable.
- **Too heavy anyway?** Add `class="dash-lite"` to the `<html>` tag.

## Limits

- It needs a recent browser. It relies on CSS `color-mix()`, `@property` and `backdrop-filter`.
- `checks/browser_check.py` was run in headless Chrome and Edge on Windows. Firefox, Safari, phones and printing have not been tested.
- The switch to the lighter look above 8 MB is tested in code, but no real multi-megabyte page has been timed in a browser.
- `SKILL.md` has not been tried as an installed skill yet.
- The contrast check covers text on flat and gradient surfaces. It does not measure the soft background light behind the glass.
- The injector follows a page's dark mode if it uses `data-theme="dark"` or a `dark` / `dark-mode` class. Pages that only follow the system setting stay on the light look.
- It is for web pages, not email. Mail clients ignore most of this CSS.
- Everything in a single file can be read by whoever has the file. Filters are for convenience, not access control.

## Layout

```
assets/brand.css               the colours to change
assets/dashboard.css           layout, tables, cards, status colours
assets/glass-motion.css        frosted surfaces, background light
assets/motion.js               motion, no libraries
skin/dashboard_skin.py         the injector
skin/adapters/                 two example adapters
demo/dashboard.html            the built demo: open this
demo/template.html             its source
demo/build_demo.py             builds the demo pages, makes the synthetic data
demo/plain_report.html         an ordinary page, before the injector
demo/plain_report_styled.html  the same page after it
checks/check.py                fast checks, standard library only
checks/browser_check.py        optional browser checks and screenshots (needs Playwright)
SKILL.md                       lets Claude Code use this folder as a skill
```

To use it as a Claude Code skill, copy the folder to `~/.claude/skills/single-file-dashboard-kit`.

---

*Built by Dylan Krpan in a production retail environment; all data here is synthetic.*
