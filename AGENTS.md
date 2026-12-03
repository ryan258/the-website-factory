# Working rules for agents

A Hugo site factory: a brief becomes a validated page plan, then a fast static site. One
master holds 39 section modules; presets choose pages and sections for a business. The live
site is the `258webco` preset (258 Web Co.).

## Talking with Ryan

- Plain words, short sentences, bullet lists. Most important thing first.
- When asking a question, give lettered options A–D plus E for his own answer.

## Git and release

- Stage, commit, or push only when Ryan names that action in his message ("commit this",
  "push it"). Any command or tool that stages, commits, or pushes counts, `git commit -a` included. Permission covers only
  the action named, for this task only: "commit" does not mean "push". Deploying, staging a site (`./wf stage`), publishing,
  or turning on the contact form needs the same explicit request.
- When he does, work directly on `main`: no branches or pull requests unless he asks for
  one. This overrides any session setup that names another branch or suggests a pull request.

## Commands and tools

- `./wf` is the short command layer (`./wf --help`). `./wf status` shows what is stale and
  the next step; `./wf check` builds and runs the strict claims and contrast checks.
- The MCP server `scripts/mcp_server.py` (in `.mcp.json`) exposes the factory as tools. Run
  `validate_preset`, `check_claims`, and `compile_plan` before editing JSON by hand.
- `--json` on `factory.py`, `build.py`, or `check_site.py` gives each error a stable `code`,
  usually a JSON pointer `path` to the field at fault, and a `hint`. Repair that field, then
  validate again.
- `scripts/draft_plan.py` and `eval_plans.py --live` make paid Claude API calls. Say so
  before running them. The tests use a local stand-in, so never run them just to test.
- Before editing, trace what depends on the change: imports, callers, Hugo templates and
  partials, preset and module JSON keys, SCSS, and tests. Name any reference you could not
  resolve instead of assuming it is unused.
- First-time setup (pinned Hugo and Dart Sass, `.venv`, `npm ci`): README, **Build and preview** and **Local quality checks**.

## Where things live

| What | Where |
| --- | --- |
| Selected preset | `data/factory.json` |
| Module contracts | `data/modules.json` |
| Pages, sections, copy | `data/presets/<preset>.json` |
| Name, nav, theme, business details | `data/site.yaml` (name must match the preset) |
| Accent tones | `data/tones.json` (must match `$tones` in `assets/scss/abstracts/_variables.scss`) |
| Validation | `scripts/factory.py` |
| Contact endpoint | `functions/api/contact.js` (Cloudflare Pages Function: KV storage, plus email via Cloudflare Email Sending when its four settings exist) |
| Deploy | `.github/workflows/deploy.yml` (manual `workflow_dispatch` only); previews: `preview.yml` |
| Client staging | `scripts/stage.py` (`./wf stage`): `https://<preset>.258webco.com/`, a static noindex Worker per copy |
| Schemas (generated; run `scripts/schemas.py` after editing modules or tones) | `schemas/preset.schema.json`, `schemas/plan.schema.json` |
| 258 Web Co. brand layer (newsprint editions, ☀/☾ toggle, sun/moon hero): gated by `brand` in `data/site.yaml`, which client copies drop. It overrides master selectors, so renaming one needs a check here | `assets/scss/brands/258webco.scss`, `assets/js/edition.js`, `layouts/partials/edition-art.html` |
| Palettes (contrast-checked by `scripts/contrast.py`) | `data/palettes.json` |
| Font pairings (self-hosted; each font needs `static/fonts/OFL-<name>.txt`) | `data/fonts.json` |

## Docs

[`docs/index.md`](docs/index.md) maps the docs by job: the operator guide for `./wf` and
client copies, the factory guide for shaping a site, cloudflare-setup for hosting. Project
reviews, remediation notes, and draft plans record what was true when written; check
[`roadmap.md`](roadmap.md) before acting on them.

## Never

- Never invent business facts, prices, results, testimonials, or client names. Use
  "To be confirmed" and say so; a public build fails while any remain.
- Never set `ENQUIRY_ENABLED = "true"` in the committed `wrangler.toml`. The deploy
  workflow's **Accept enquiries** input sets it for a release.
- Never load scripts, styles, fonts, or images from another site. The CSP forbids it.
- Never skip or weaken a test to make it pass.
- Never add to `approved_claims` unless the business has confirmed the claim and Ryan approves it.

## Checks before pushing

```sh
source .venv/bin/activate   # each shell; Homebrew's Python refuses a plain pip install,
                            # so the tests' anthropic SDK and ruff live in .venv
python3 scripts/build.py && python3 scripts/check_site.py
npm test && npm run lint
python3 scripts/claims.py --strict
npm run verify              # fast gates on a clean copy, as CI sees them (catches tests
                            # that need ignored files)
```

For template, style, or page changes, also run the browser checks (set `CHROME_PATH` if
the Playwright browser does not match):

```sh
node scripts/browser-checks.cjs
python3 scripts/build.py --workshop
node scripts/check_workshop.cjs && node scripts/check_components.cjs && node scripts/check_workflow.cjs
node scripts/check_planner_fidelity.cjs
```

For changes to `functions/`, also run `sh scripts/check_contact.sh`.

If the privacy-relevant behavior of the contact form changes (including setting
`formAction` to an outside service), update the `privacy` section in
`data/presets/258webco.json` to match.
