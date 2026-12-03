# 258 Web Co. Newsprint Editions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the 258webco preset a quiet newsprint look with a Morning Edition (day) and Late Edition (night), a remembered ☀/☾ toggle, and a halftone sun/moon hero, without touching any other preset or client copy.

**Architecture:** A `newsprint` palette in `data/palettes.json` feeds a separate brand stylesheet (`assets/scss/brands/258webco.scss`) that `head.html` links only for the `258webco` preset outside `site-kit`. A tiny blocking `assets/js/edition.js` sets `html[data-edition]` before paint and drives the header toggle. A new hero art value `edition` renders the sun/moon.

**Tech Stack:** Hugo templates, Dart Sass via `css.Sass` with `hugo:vars`, plain JS, Playwright + axe (`scripts/browser-checks.cjs`), Python unittest.

**Spec:** `docs/superpowers/specs/2026-12-03-newsprint-editions-design.md`

## Global Constraints

- No commit, stage or push steps: Ryan names those actions himself (AGENTS.md).
- No new fonts, images or dependencies. Fraunces and Inter come from `static/fonts/`.
- CSP: `script-src 'self'; style-src 'self'`. No inline scripts or `style=` attributes.
- Public JS bundles under 5000 bytes gzip; CSS bundles under 20000 bytes gzip (`check_site.py`).
- Preloaded fonts stay under 90000 bytes; Fraunces is not preloaded.
- Every palette text pair reaches 4.5:1 (`scripts/contrast.py`).
- No invented facts in decorative text: only `site.yaml` name and `location`.
- `data/site.yaml` theme block is not changed.
- Motion only on toggle, and none under `prefers-reduced-motion: reduce`.

## Review Focus

1. Storage blocked (private mode, disabled storage): `edition.js` must not throw; the toggle still flips the current page.
2. Stored choice beats OS: OS dark + stored `day` shows day; OS light + stored `night` shows night.
3. No JavaScript: the toggle stays hidden and the OS preference decides.
4. Reduced motion: the sun/moon change has no transition.
5. Other presets and client copies: no brand stylesheet, no `edition.js`, no toggle.

Each has a test in the owning task below.

---

### Task 1: `newsprint` palette

**Files:**
- Modify: `data/palettes.json` (add `newsprint` after `studio`)
- Regenerate: `schemas/preset.schema.json`, `schemas/plan.schema.json` via `python3 scripts/schemas.py`

**Interfaces:**
- Produces: `hugo.Data.palettes.newsprint.colors` with the 14 keys of `contrast.KEYS`.

- [ ] **Step 1:** Add the entry. `label` "Newsprint", `use` "Cream paper by day, ink-black by night; the 258 Web Co. editions". Fixed values: `paper #f4efe3`, `ink #111111`, `accent #ffc400`, `accent_text #111111`, `dark_paper #0e0f12`, `dark_ink #efe9da`, `dark_link #ffd21a`. Choose `mist`, `line`, `muted`, `link`, `dark_mist`, `dark_line`, `dark_muted` in the same warm family.
- [ ] **Step 2:** Run `python3 scripts/contrast.py`. Expected: "Contrast passed". Adjust the chosen values until it does.
- [ ] **Step 3:** Run `python3 scripts/schemas.py && python3 scripts/test_schemas.py && python3 scripts/test_library.py`. Expected: OK; `newsprint` appears in the palette enum.

### Task 2: Edition switch (tokens, script, toggle)

**Files:**
- Create: `assets/js/edition.js`
- Create: `assets/scss/brands/258webco.scss` (this task: tokens, toggle and dateline only)
- Modify: `layouts/partials/head.html` (brand gate, stylesheet, script, theme-color metas)
- Modify: `layouts/partials/header.html` (toggle button, dateline)
- Test: `scripts/browser-checks.cjs`, `scripts/test_starter.py`

**Interfaces:**
- Consumes: `newsprint` palette (Task 1).
- Produces: `html[data-edition="day"|"night"]`, set before first paint whenever JS runs; `localStorage` key `edition`; button `.edition-toggle` with `aria-pressed` (`true` = night); Sass vars `np.$<palette key>` plus `np.$fraunces_url` inside the brand stylesheet; a `$brand` boolean in `head.html` (`and (eq $presetSlug "258webco") (ne .Section "site-kit")`), and the same gate repeated in `header.html`.

- [ ] **Step 1: Write failing tests.** In `browser-checks.cjs`, after the route loop, add a home-page edition block (skipped when `.edition-toggle` is absent):
  - OS `light`, click toggle → `document.documentElement.dataset.edition === 'night'`, `aria-pressed === 'true'`; reload → still `night`; axe clean.
  - OS `dark` with `localStorage.edition = 'day'` (set via `addInitScript`) → `dataset.edition === 'day'` on `DOMContentLoaded`, and body background equals the palette `paper`.
  - New context with `javaScriptEnabled: false` → `.edition-toggle` not visible.
  - New context whose init script makes `localStorage.getItem`/`setItem` throw → no page errors (`page.on('pageerror')`), and clicking the toggle still sets `night`.
  Any failure goes into `failures`.
  In `test_starter.py` `test_new_instance_build_and_edited_content`, assert `'edition-toggle'` and `'edition.'` are not in `home`, and no `public/css/*` file name contains `258webco`.
- [ ] **Step 2:** `python3 scripts/build.py && node scripts/browser-checks.cjs`. Expected: FAIL (no toggle yet means the block is skipped, so first temporarily assert the toggle exists on the 258 home to see the failure). Then `python3 scripts/test_starter.py`: passes already (guard for regressions).
- [ ] **Step 3: Implement.**
  - `edition.js`: on load, read `edition` from storage (try/catch), set `dataset.edition` if stored. On `DOMContentLoaded`, unhide `.edition-toggle`, sync `aria-pressed` with the effective edition (stored, else `matchMedia('(prefers-color-scheme: dark)')`), and on click flip it, set the attribute, try to store it.
  - `head.html`: compute `$presetSlug` before the stylesheet block. When `$brand`: compile `scss/brands/258webco.scss` with vars `merge (index hugo.Data.palettes "newsprint").colors (dict "fraunces_url" ("fonts/fraunces-latin-variable.woff2" | relURL))`, minify and fingerprint like `main.css`, link it after `main.css`; add `<script src=… integrity=…>` without `defer`; add `<meta name="theme-color">` pairs with `media="(prefers-color-scheme: light|dark)"` using `paper` / `dark_paper`.
  - Brand SCSS tokens: `:root` sets the day palette onto the existing custom properties (`--ink`, `--paper`, `--mist`, `--line`, `--accent`, `--accent-text`, `--link`, `--muted`); a night mixin sets the `dark_*` values plus `color-scheme: dark`; apply it on `:root[data-edition="night"]` and inside `@media (prefers-color-scheme: dark)` on `:root:not([data-edition="day"])`; `:root[data-edition="day"]` sets `color-scheme: light`.
  - `header.html` (gated): `<button class="edition-toggle" type="button" aria-pressed="false" hidden><span aria-hidden="true">☀ / ☾</span> Night edition</button>`, placed before `.mobile-menu` so it stays in the bar on small screens; a dateline `<p class="masthead__dateline">` holding `<span class="ed-day">Morning Edition</span><span class="ed-night">Late Edition</span>` and `site.location`, the inactive span hidden by CSS per edition.
- [ ] **Step 4:** `python3 scripts/build.py && node scripts/browser-checks.cjs && python3 scripts/test_starter.py && python3 scripts/check_site.py`. Expected: all pass, JS under budget.

### Task 3: Newsprint styling across the site

**Files:**
- Modify: `assets/scss/brands/258webco.scss`

**Interfaces:**
- Consumes: tokens and `data-edition` (Task 2). Selectors come from `assets/scss/layout/_header.scss`, `_footer.scss`, `components/_button.scss`, `_card.scss`, `pages/_factory.scss`: override, never edit those files.

- [ ] **Step 1:** Masthead: `@font-face` Fraunces (`font-display: swap`, `np.$fraunces_url`); `.brand span` in Fraunces 800–900; `.header` bottom `3px double var(--ink)`; dateline in small caps tracked uppercase between 1px rules.
- [ ] **Step 2:** Body: paper grain on `body` at low opacity (`mix-blend-mode`/opacity tuned per edition); section heads with a 1px rule above; cards and `.fm-*` items radius 0, no shadow, divided by `1px solid var(--line)`; buttons square, `2px solid var(--ink)`, `box-shadow: 3px 3px 0 var(--ink)`; footer top double rule.
- [ ] **Step 3:** Night extras: `img { filter: brightness(.88) }` at night only; `::selection` and `:focus-visible` outline in `var(--accent)`; links in `--link` (the yellow).
- [ ] **Step 4:** `python3 scripts/build.py && python3 scripts/check_site.py && node scripts/browser-checks.cjs`. Expected: pass (axe contrast in both OS modes, no overflow at 320–1200, CSS under budget). Then screenshot home, services, pricing, guides and contact in day and night at 1280 and 375 and review by eye against the spec.

### Task 4: Halftone sun/moon hero

**Files:**
- Create: `layouts/partials/edition-art.html`
- Modify: `layouts/partials/factory/module.html:14` (add `else if eq $d.art "edition"` branch)
- Modify: `data/presets/258webco.json` (`sections.hero.art`: `"factory"` → `"edition"`)
- Modify: `assets/scss/brands/258webco.scss`
- Test: `scripts/browser-checks.cjs`

**Interfaces:**
- Produces: `<div class="edition-art" aria-hidden="true"><span class="edition-art__orb"></span></div>`.

- [ ] **Step 1: Failing test.** In the Task 2 home block: with `reducedMotion: 'reduce'` emulated, `getComputedStyle(.edition-art__orb).transitionDuration` is `0s`; `.edition-art__orb` exists on the 258 home.
- [ ] **Step 2:** Run browser checks. Expected: FAIL (no orb).
- [ ] **Step 3: Implement.** Partial and branch as above; `factory` stays for other presets. Orb: accent radial-gradient dots on a ~9px grid inside a circle. Night: larger gaps, a `mask` offset circle cutting a crescent, `drop-shadow` glow in `--link`. `transition` on mask/background only inside `@media (prefers-reduced-motion: no-preference)`.
- [ ] **Step 4:** `./wf check && node scripts/browser-checks.cjs`. Expected: pass. Screenshot the hero in both editions.

### Task 5: Full gates

- [ ] **Step 1:** Run, in `.venv`: `python3 scripts/build.py && python3 scripts/check_site.py`, `npm test && npm run lint`, `python3 scripts/claims.py --strict`, `python3 scripts/contrast.py`, `node scripts/browser-checks.cjs`, `python3 scripts/build.py --workshop && node scripts/check_workshop.cjs && node scripts/check_components.cjs && node scripts/check_workflow.cjs`, `node scripts/check_planner_fidelity.cjs`, `npm run verify`. Expected: all pass.
- [ ] **Step 2:** Confirm the site-kit pages carry no `258webco` stylesheet or toggle (`grep -L` over `public/site-kit/**/index.html`).
- [ ] **Step 3:** Report to Ryan with day/night screenshots. Nothing staged or committed.
