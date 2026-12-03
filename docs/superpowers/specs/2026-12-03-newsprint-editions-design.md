# 258 Web Co.: Morning Edition / Late Edition (design)

Status: draft for Ryan's approval. 2026-12-03.

## Intent

The 258 Web Co. site works but looks generic. Give it a minimalist newsprint identity, with
day and night as the idea rather than a color swap: a **Morning Edition** (cream newsprint,
black ink, yellow halftone sun) and a **Late Edition** (ink-black paper, off-white type, the
sun turned into a glowing crescent moon).

## Decisions (Ryan)

- 258 Web Co. only. Client sites and other presets keep the neutral master look.
- Quiet newsprint, not loud pop art: type, rules, one halftone sun/moon. No speech bubbles or
  starbursts.
- Built as a brand layer that loads only for the `258webco` preset (option 1 of 3, below).
- Whole site gets the newsprint treatment; only the home hero gets the sun/moon.
- A ☀/☾ toggle that remembers the visitor's choice; without it the OS setting decides.

## Goals

- Every page reads as one newspaper: masthead header, double rules, column-style cards.
- Light/dark designed per mode, not inverted: each edition has its own tones, texture and
  hero art, and the switch never flashes the wrong mode on load.
- Stays inside every existing gate: contrast, CSP, asset budgets, browser checks, claims.

## Non-goals

- Other presets, client copies, the workshop/site-kit pages.
- New fonts, images or dependencies.
- Motion beyond the sun-to-moon change (and none under reduced motion).

## Anti-goals

- Anything that makes a client site built from the master look like 258 Web Co.
- Newspaper jokes that state facts: no invented dates, figures, speeds or quotes. Decorative
  text uses only facts already in `data/site.yaml` (name, "Bentonville, AR").
- A cluttered page. If an element is not type, a rule, or the sun/moon, it needs a reason.

## Approaches considered

1. **Brand stylesheet keyed to the preset** (chosen). Separate SCSS compiled and linked only
   when the preset is `258webco`; master untouched; client copies never load it.
2. Palette plus font pairing only. Cheapest, but can change only colors and fonts: no
   masthead, rules or sun/moon. Dropped as too thin.
3. Overrides inside `main.scss` behind a body class. One stylesheet, but every client site
   ships 258's CSS and the master is coupled to one brand.

## Design

**Colors.** A new `newsprint` palette in `data/palettes.json` holds both editions' tokens, so
`scripts/contrast.py` checks them like every other palette. `head.html` passes it to the
brand stylesheet as Sass vars. `data/site.yaml` theme is not changed: a client copy made
without a palette inherits that block, and it must stay neutral.

- Morning: paper `#f4efe3`, ink `#111`, accent `#ffc400`.
- Late: paper `#0e0f12`, ink `#efe9da`, accent unchanged (palettes carry no dark accent),
  links and glow in `#ffd21a`.
- Exact mist/line/muted/link values settled against contrast.py.
- Side effect: `newsprint` becomes a palette any client copy can pick. It changes colors
  only; the masthead and sun/moon stay 258-only.

**Brand layer.** `assets/scss/brands/258webco.scss`, linked from `head.html` after
`main.css` when the preset is `258webco` and the section is not `site-kit`.

- Header becomes a masthead: wordmark in Fraunces (already self-hosted, not preloaded), a
  dateline rule with the edition name and location, nav kept as is, double rule beneath.
- Section heads get a thin rule above; cards lose radius and shadow and are divided by rules.
- Buttons: square, 2px ink border, 3px offset ink shadow.
- Headlines stay Inter at heavy weight.
- Night extras: images dimmed slightly, paper grain blended for a dark surface, yellow focus
  ring and selection, `theme-color` meta per mode.

**Mode switch.**

- Night tokens apply when `html[data-edition="night"]`, or when the OS prefers dark and
  `data-edition` is not `"day"`. `color-scheme` follows the active edition.
- `assets/js/edition.js`, self-hosted and loaded without `defer` in `<head>`: reads
  `localStorage`, sets `data-edition` before paint, then wires the header button
  (`aria-pressed`, visible label "Morning edition" / "Late edition"). The button ships
  `hidden` and the script reveals it, so without JavaScript there is no dead control.
- Under the 5 KB JS budget; CSP `script-src 'self'` already allows it.

**Hero art.** New `"art": "edition"` value handled in `module.html` with a small partial: a
halftone disc (CSS radial-gradient dots in the accent). At night a mask cuts it into a
crescent with a soft glow. The change animates only when the toggle is used and motion is
allowed. The 258webco hero switches from `"factory"` to `"edition"`; `"factory"` stays for
other presets.

## Touches and checks

- `data/palettes.json`; `scripts/schemas.py` if palette names are enumerated in a schema.
- `layouts/partials/head.html`, `header.html`, `factory/module.html`, new hero partial.
- `data/presets/258webco.json` hero `art`.
- Gates: `contrast.py`, `./wf check`, `npm test && npm run lint`, `claims.py --strict`,
  `browser-checks.cjs` and the workshop checks, `npm run verify`.
- Any test that pins the 258 hero art or header markup is updated to the new design, not
  weakened.

## Left to the builder

- Exact spacing, sizes, mist/line/muted values (within contrast).
- Toggle placement on mobile (inside the header bar, not the menu).
