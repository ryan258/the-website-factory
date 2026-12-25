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
  `validate_preset`, `check_claims`, and `compile_plan` before editing JSON by hand. Its `stage_site`
  and `draft_plan` tools are off until Ryan sets `WF_ALLOW`. Never set it yourself.
- `--json` on `factory.py`, `build.py`, or `check_site.py` gives each error a stable `code`,
  usually a JSON pointer `path` to the field at fault, and a `hint`. Repair that field, then
  validate again.
- `scripts/draft_plan.py` and `eval_plans.py --live` make paid Claude API calls (a draft that
  cannot be built is repaired once, which is a second call). Say so before running them. The tests use a local stand-in, so never run them just to test.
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
| Name, logo, nav, theme, business details | `data/site.yaml` (name must match the preset; email and phone must match the contact page, `./wf facts` sets both) |
| Fixed visitor wording (table headings, link labels, project brief step 2) | `data/strings.json`; a preset's `strings` overrides it |
| Accent tones | `data/tones.json` (must match `$tones` in `assets/scss/abstracts/_variables.scss`) |
| Validation | `scripts/factory.py` |
| Contact endpoint | `functions/api/contact.js` (Cloudflare Pages Function: KV storage, plus email via Cloudflare Email Sending when its four settings exist) |
| Deploy | `.github/workflows/deploy.yml` (manual `workflow_dispatch` only); previews: `preview.yml` |
| Client staging | `scripts/stage.py` (`./wf stage`): `https://<client-name>.258webco.com/` (the name in the copy's `wrangler.toml`), a static noindex Worker per copy |
| Client-edited delivery | `scripts/package.py` (`./wf package`): readable pages plus a Worker for the client's own account; it reuses `functions/api/contact.js`. After a fix to that file, `./wf package --list` says who needs it |
| Tool versions | `.hugo-version`, `.sass-version`, `.wrangler-version`. The last must match `package.json`, the lockfile and both workflows (`test_smoke.py` checks) |
| Schemas & module reference (generated; run `scripts/schemas.py` after editing modules, tones, presets, palettes, or fonts) | `schemas/preset.schema.json`, `schemas/plan.schema.json`, `docs/reference/modules.md` |
| 258 Web Co. brand layer (newsprint editions, ☀/☾ toggle, sun/moon hero): gated by `brand` in `data/site.yaml`, which client copies drop. It overrides master selectors, so renaming one needs a check here (`test_ready.py` fails when a class it styles is gone) | `assets/scss/brands/258webco.scss`, `assets/js/edition.js`, `layouts/partials/edition-art.html` |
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
node scripts/check_turnstile.cjs
python3 scripts/build.py --workshop
node scripts/check_workshop.cjs && node scripts/check_components.cjs && node scripts/check_workflow.cjs
node scripts/check_planner_fidelity.cjs
```

For changes to `functions/` or `scripts/package.py`, also run `sh scripts/check_contact.sh` and
`sh scripts/check_package.sh`.

If the privacy-relevant behavior of the contact form changes (including setting
`formAction` to an outside service), update the `privacy` section in
`data/presets/258webco.json` to match.

<!-- gitnexus:start -->
# GitNexus — Code Intelligence

This project is indexed by GitNexus as **the-website-factory**.

> Index stale? Run `node .gitnexus/run.cjs analyze --index-only` from the project root — it auto-selects an available runner. No `.gitnexus/run.cjs` yet? Bootstrap with `npx`, `bunx`, or `pnpm dlx` — e.g. `bunx gitnexus@latest analyze` (npm 11 npx crash; #1939).

## Always Do

- **MUST run impact before editing.** Use `impact({target: "symbolName", direction: "upstream"})` or `node .gitnexus/run.cjs impact "symbolName" --direction upstream --repo .`; report callers, processes, and risk. Never substitute grep for graph analysis.
- **MUST analyze graph changes before committing.** Use `detect_changes({scope: "all"})` (MCP) or `node .gitnexus/run.cjs detect-changes --scope all --repo .` (CLI fallback). `partial: true` or `truncated: true` is not a clean check — a zero means unseen, not unaffected; re-run it. For regression review: `detect_changes({scope: "compare", base_ref: "main"})` or `node .gitnexus/run.cjs detect-changes --scope compare --base-ref "main" --repo .`.
- MUST warn on HIGH/CRITICAL `risk` pre-edit; never use `riskSharedAxes` to waive a HIGH/CRITICAL `risk` warning. Compare File/symbol: MCP File omits axes; Graph-RAG expands File.
- **MUST treat `risk: UNKNOWN` as unresolved, not as low.** An empty caller set is not evidence the symbol is unused — it can also mean the callers are not resolvable by the index (plain-object property access, dynamic dispatch, cross-language calls). `impact` pairs `UNKNOWN` with a `riskNote` saying so. Confirm with a text search before treating the symbol as safe to change or delete; do not proceed on the strength of a zero.
- **MUST use `query({search_query: "concept"})` for concepts/flows, `context({name: "symbolName"})` for a named symbol, or `impact` for blast radius, on read-only callers, dependencies, imports, or execution flow.** Graph first; text search only for empty/`UNKNOWN`/literals.
- For security review, `explain({target: "fileOrSymbol"})` lists taint findings (source→sink flows; needs `analyze --pdg`).

## Never Do

- NEVER edit a function, class, or method before MCP/CLI impact analysis.
- NEVER ignore HIGH or CRITICAL risk warnings from impact analysis, and never read `UNKNOWN` as an all-clear — it means the walk could not answer, which is the one verdict that requires confirming by other means.
- NEVER rename symbols with find-and-replace — use `rename` which understands the call graph.
- NEVER commit before MCP/CLI graph change analysis.

## Resources

| Resource | Use for |
| --- | --- |
| `gitnexus://repo/the-website-factory/context` | Codebase overview, check index freshness |
| `gitnexus://repo/the-website-factory/clusters` | All functional areas |
| `gitnexus://repo/the-website-factory/processes` | All execution flows |
| `gitnexus://repo/the-website-factory/process/{name}` | Step-by-step execution trace |

## CLI

| Task | Read this skill file |
| --- | --- |
| Understand architecture / "How does X work?" | `.claude/skills/gitnexus-exploring/SKILL.md` |
| Blast radius / "What breaks if I change X?" | `.claude/skills/gitnexus-impact-analysis/SKILL.md` |
| Trace bugs / "Why is X failing?" | `.claude/skills/gitnexus-debugging/SKILL.md` |
| Rename / extract / split / refactor | `.claude/skills/gitnexus-refactoring/SKILL.md` |
| Tools, resources, schema reference | `.claude/skills/gitnexus-guide/SKILL.md` |
| Index, status, clean, wiki CLI commands | `.claude/skills/gitnexus-cli/SKILL.md` |

<!-- gitnexus:end -->
