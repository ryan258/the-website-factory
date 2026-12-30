# The Website Factory

Start with [the operator guide](docs/operator-guide.md), [the delivery guide](docs/delivery.md), or [the docs map](docs/index.md). See [roadmap.md](roadmap.md) for open priorities and [CHANGELOGS.md](CHANGELOGS.md) for completed milestones.

```sh
./wf status       # plain-text summary of build freshness, claims, placeholders, and review (--json for full output)
./wf review       # changed fields grouped by page with old -> new text since owner review
./wf questions    # email-ready client questionnaire from open placeholders and missing facts
./wf launch-check # read-only pre-flight check before going live
./wf new          # guided creation, with lettered choices
./wf facts        # guided business details for data/site.yaml, one question at a time
./wf open         # build and serve the saved source locally (--watch rebuilds on edits)
./wf backup       # source archive under reports/backups/ (skips enquiries* files)
./wf care         # care-plan check of live sites in care-sites.txt (GET only)
./wf upgrade ../client   # send committed factory fixes to a client copy (dry run; add --write)
./wf package ../client ../site --domain example.com   # a folder the client owns and edits (--list: whose form needs a fix)
./wf stage [../client]   # publish a noindex, form-off copy to https://<client-name>.258webco.com/ (--draft, --replace, --list, --unstage)
```

All helper scripts now require **Python 3.11+** for shared TOML parsing. The optional
contractor adapter also needs `python3 -m pip install -r requirements-vertical.txt`
in the interpreter that runs the launcher. No installation or live integration is
implicit in these commands.


A web agency storefront backed by an internal website production system. Clients buy a website shaped around their business; reusable components, presets, and checks help us deliver it consistently.

See the [brand and marketing kit](docs/brand/README.md) for studio positioning, visual and voice guides, campaign assets, and the market SWOT.

## Shared scaffold ownership

`the-website-factory/scripts/scaffold_core.py` owns source-copy validation,
exclusions and provenance for all three masters. Each vertical still owns its
content, page selection and client neutralization. From the factory checkout:

```sh
python3 scripts/vertical_site.py contractor --destination /path/to/new-site --name "Example Contractor" --slug example-contractor --specialty septic
python3 scripts/vertical_site.py restaurant --destination /path/to/new-site --name "Example Restaurant" --slug example-restaurant --preset diner
```

The destination parent must exist; an existing destination is never overwritten.
These commands require the sibling `jones-construction` or `hot-eats` checkout.
Each keeps its own `sculpt.py` command. The generic
`new_site.py` preset workflow also uses the same copy implementation.

Every generated client receives its own `scripts/scaffold_core.py` and
`scripts/scaffold-origin.json` (contract version and SHA-256). A generated site
can create another copy without the Projects folder or the factory installed.
It is a frozen copy: future factory edits do not silently alter delivered sites.
Approvals, credentials and connected delivery are never granted by this receipt;
the existing vertical reset checks still apply. No template layouts or vertical
module libraries were removed by this consolidation.

## Direction and current state

The public site explains services, examples, scope, and the client journey. The internal factory keeps the broad section library and workshop. Each client gets a separate copy with its own branding, content, page composition, and selected capabilities.

The operating cycle is **choose a complete starter → chisel pages and components → confirm brief and scope → review → verify and hand over → improve the master**. Read [the agency workflow](docs/agency-workflow.md) for responsibilities and the two preview commands. The live studio site (`258webco`) is 258 Web Co.; the `agency` preset remains a fictional reference composition.

The construction preset adapts reusable page patterns from the sibling `jones-construction` project: a photo-led trade homepage, linked service-detail and project-story pages, practical coverage information, and a browser-only project brief. Its business identity, project stories, contacts, and images are fictional examples; Jones-specific approvals and integrations are not copied into client sites.

**Available now:**

- 39 module families with 117 variants (three per family), a low-fidelity project workspace at `/site-kit/`, a component reference at `/site-kit/catalog/`, an interactive Living Style Guide at `/site-kit/style-guide/`, twelve presets (nine business compositions plus three creator starters: `creator-portfolio`, `creator-writer`, `creator-audio`), seven contrast-checked palettes, five self-hosted font pairings, guided client setup, AI and agent tools, validated page composition, and a client-copy command that selects the preset and excludes the workshop.
- The fictional agency reference has the brief's five pages (Home, Services, Work, Pricing, Contact), four case studies, and a disabled contact form.
- Most business presets start with Home, Services, About, and Contact; the new construction example adds work, a local project brief, and Privacy; the live `258webco` preset has Home, Services, Guides (plus six small-business guide pages), Contact, and Privacy.

**Internal planning:**

- run `python3 scripts/build.py --workshop --serve --port 1314` and open `/site-kit/`.
- Choose **Start with a complete site** to load a preset's pages, sections, and draft copy directly into the editor; remove anything the site does not need before filling in client details.
- The default is the compact local-service composition.
- Choose **Start with a blank plan** only when no existing starter fits.
- Starters carry complete versioned section structures, stable anchors, item fields, secondary actions, and theme choices; dedicated input controls preserve structured items from being overwritten by paragraph proposals.
- Plans can still be reviewed and compiled into presets via `python3 scripts/from_plan.py`.
- The reference catalog at `/site-kit/catalog/` compares the agency, contractor, construction, consultant, local-service, clinic, restaurant, and non-profit compositions.
- Open a catalog row and choose **Full width** or **Compare layouts** to inspect its live variants, or visit `/site-kit/style-guide/` for design tokens and UI component specimens.
- All examples are labeled as fictional.
- Delivery and publication require real business information and a separate owner decision.

See [the factory guide](docs/factory-guide.md) for composition editing, module contracts, and the client handover workflow. See [101 ways to use this](docs/101-ways-to-use-this-for-fun-and-profit.md) for practical, paid uses: monthly care plans, local-business builds, rescue work, and AI-assisted production. See [current acceptance](docs/acceptance.md) for measured verification and its limits. See [the roadmap](roadmap.md) for strategic direction and planned evolution, and [CHANGELOGS.md](CHANGELOGS.md) for completed milestone history.

## The kitchen-sink master

### Reusable section library

The library includes these section families:

| Family | Intended options |
| --- | --- |
| Hero and introduction | Split with artwork, centered, and compact introductions |
| Services | Cards, detailed service sections, comparisons, and related services |
| Features and capabilities | 3-column feature cards with bullets and alternating split graphic rows |
| Work and proof | Project galleries, case studies, before/after comparisons, testimonials, and supported results |
| Social proof and logos | Partner/client grid marks and subtle inline accreditation bars |
| People and business | About, team, values, credentials, and service areas |
| Process and answers | Process steps, FAQs, preparation guidance, and useful resources |
| Timeline and milestones | Connected vertical milestone spines and phase cards |
| Bento showcase | Asymmetric mosaic clusters and compact proof cards |
| Offers and contact | Pricing or scope guidance, calls to action, contact details, and inquiry forms |
| Decision support | Service fit and alternatives; included versus separately agreed scope |
| Preparation and arrival | Preparation checklists, opening hours, directions, and access information |
| Menus and sessions | Readable item lists, price or scope tables, event agendas, and session cards |
| Practical help | Business-approved policies, definitions, and support routes |
| Access and participation | Access arrangements, eligibility, and booking steps |
| Fulfilment and specifications | Delivery or collection options and labelled technical details |
| Documents and updates | Document links, dated updates, and temporary announcements |

All 39 families are selectable in the low-fidelity planner. New practical components include copy and accessibility guidance, plus blank planning sections; reference examples never become approved client copy automatically. See [the component expansion guide](docs/component-library.md).

Every module has a stable identifier, a clear purpose, documented content inputs, supported variants, dependencies, and an example. Required content is validated before a build; optional copy is omitted when absent. Sample testimonials, credentials, prices, coverage, and results remain clearly fictional until replaced with supported business facts.

### Visual workshop and Living Style Guide

The `/site-kit/catalog/` catalog shows the available modules and their variants with fictional example content. The living style guide at `/site-kit/style-guide/` shows active color and typography tokens, client palettes and font pairings, interactive tools (`assets/js/style-guide.js`: WCAG contrast checker, spacing playground, and preset homepage section composer), and page assembly patterns. Compare live card, table, and disclosure variants, then open their matching preset configuration and rendered HTML. Native disclosures work with a keyboard and without JavaScript.

The workshop is an internal development surface, omitted from the default agency build. Client review focuses on the selected client site. Client copies exclude it from emitted pages, navigation, search, and sitemaps. Keep the reference homepage a deliberate composition that demonstrates the design.

### Page composition and business presets

Each page declares its ordered section selection and variants through validated JSON configuration. Business identity, editorial content, visual theme, and page composition have separate configuration surfaces.

Choose from twelve presets — nine business compositions (`agency`, `contractor`, `construction`, `consultant`, `local-service`, `clinic`, `restaurant`, `nonprofit`, `258webco`) and three creator starters (`creator-portfolio`, `creator-writer`, `creator-audio`) — and optionally a palette (`--palette studio|forest|harbor|terracotta|plum|earthworks|newsprint`) and a font pairing (`--fonts modern|editorial|warm|friendly|readable`). Construction defaults to the earthworks palette and editorial font pairing. Presets select an initial composition; they do not establish which services a business offers or supply approved copy. Typography, imagery, colors, tone, and layout remain editable.

### Complete selection and removal

- Section selections determine rendered modules.
- Page selections determine emitted content, navigation, and sitemap entries.
- Links to omitted pages, missing dependencies, unknown variants, and unknown modules fail validation.
- So does a `data/site.yaml` name that differs from the selected preset's name, because the header, footer, and titles would then name a different business than the pages.
- The output check also fails any page that loads a script, style, image, or font from another site.
- RSS is disabled, and no search index is implemented.
- Structured data (`layouts/partials/schema.html`) emits `Organization`/`LocalBusiness` metadata from `data/site.yaml` plus `BreadcrumbList`, `FAQPage`, `ItemList` of `Service`, and `Menu` nodes strictly from the sections rendered on each page, so search engines never see questions or services absent from the selected composition.

Components use a compact shared stylesheet and native HTML controls. Workshop styles are loaded only by workshop pages; images are processed when referenced, and client scaffolds without a Work page omit the agency project images. The form script is limited to Contact pages. Removing a previously published route also needs an explicit redirect or retirement decision for that client.

## Sculpting a client site

The workflow is:

1. Create a separate client copy while preserving the master's complete library.
2. Choose a starting business preset and a clear visitor goal.
3. Select and arrange pages and sections; remove anything without a useful role.
4. Apply the client's visual identity and replace examples with accurate content and authentic imagery.
5. Review the complete visitor journey, including contact behavior and missing-content states.
6. Verify the selected site's generated output and relevant browser behavior before handover.

Use `--preset` with the copy command below. Edit ordered section declarations and their content in `data/presets/<preset>.json`; edit identity and the base theme in `data/site.yaml`. The factory guide gives an example.

Client copies must start without inherited approvals, historical performance guarantees, or connected delivery. Keep business facts and delivery settings explicit. The master remains reusable; individual client work belongs in its own copy.

## Factory files

| Purpose | File |
| --- | --- |
| Unified operator launcher | `wf`, `scripts/wf.py` |
| Selected preset and workshop inclusion | `data/factory.json` |
| Module names, variants, required and optional content, dependencies | `data/modules.json` |
| Fixed visitor wording the templates add; a preset's `strings` overrides it | `data/strings.json` |
| Ordered pages, sections, and editorial copy | `data/presets/<preset>.json` |
| Full workshop sample content | `data/examples.json` (master only) |
| Composition and component rendering | `layouts/partials/factory/` |
| Configuration validation and preset selection | `scripts/factory.py` |
| Focused copy, omission, and failure-path checks | `scripts/test_factory.py` |
| Planner-to-preset compilation engine | `scripts/from_plan.py` |
| Planner compilation regression tests | `scripts/test_from_plan.py` |
| Planner semantic fidelity and single-pass client copy tests | `scripts/test_plan_fidelity.py` |
| Planner browser-to-compiler round-trip and fidelity checks | `scripts/check_planner_fidelity.cjs` |
| Cloudflare contact endpoint test harness | `scripts/check_contact.sh` |
| Contact endpoint failure paths (no account needed) | `scripts/test_contact_endpoint.mjs` |
| Read, sort (`triage`: [possible repeats and CSV review](docs/cloudflare-setup.md#review-enquiries-offline)), export, summarize, or delete (on a visitor's request, after confirmation) stored enquiries, via wrangler | `scripts/enquiries.py` |
| Enquiry reader tests (stand-in wrangler, no account) | `scripts/test_enquiries.py` |
| Accent tone colors (mirrored by Sass `$tones`) | `data/tones.json` |
| Task-oriented documentation index | `docs/index.md` |
| Cloudflare setup and deployment runbook | `docs/cloudflare-setup.md` |
| Agency process: client's own Cloudflare account, domain, email, handover outline | `docs/guide-to-hosting-on-cloudflare-on-the-cheap.md` |
| Final delivery: plain Hugo copy with no factory attached (run inside the client copy) | `scripts/eject.py` (`./wf eject`), `scripts/test_eject.py` |
| Client-edited site: readable pages, contact form and Cloudflare settings | `scripts/package.py` (`./wf package`), `scripts/test_package.py`, `scripts/check_package.sh` |
| Weekly care-plan check of live client sites (GET only) | `scripts/care.py` (`./wf care`), `scripts/test_care.py` |
| Factory fixes into a client copy, never over the client's own changes | `scripts/upgrade.py` (`./wf upgrade`), `scripts/test_upgrade.py` |
| 258 Web Co. brand layer (newsprint editions, ☀/☾ toggle, sun/moon hero): gated by `brand` in `data/site.yaml`, which client copies drop. It overrides master selectors, so renaming one needs a check here | `assets/scss/brands/258webco.scss`, `assets/js/edition.js`, `layouts/partials/edition-art.html` |
| Development staging to `https://<client-name>.258webco.com/` (noindex, form off) | `scripts/stage.py` (`./wf stage`) |
| Pinned Hugo and Dart Sass installer (`.tools/`) | `scripts/setup.py`, `scripts/test_setup.py` |
| Moving a client's domain from GoDaddy to Cloudflare | `docs/migrating-domains-from-godaddy-to-cloudflare.md` |
| Contact form Pages Function endpoint | `functions/api/contact.js` |
| Internal inventory and dotfile protection middleware | `functions/_middleware.js` |
| Which requests run Functions (`/api/*` and dotfiles only) | `static/_routes.json`, `scripts/test_smoke.py` |
| Expanded workshop, keyboard, and no-JavaScript checks | `scripts/check_workshop.cjs` |
| Practical component contract checks | `scripts/check_components.cjs` |
| Planning workspace behavior and persistence checks | `scripts/check_workflow.cjs` |
| Factory operator guide | `docs/operator-guide.md` |
| Agency delivery workflow guide | `docs/agency-workflow.md` |
| Practical component library guide | `docs/component-library.md` |
| October review remediation and verification record | `docs/remediation-2026-10-03.md` |
| Acceptance evidence, current and historical | `docs/acceptance.md` |
| Strategic direction and planned evolution | `roadmap.md` |
| Historical milestones and changelog | `CHANGELOGS.md` |
| JSON Schemas for presets and AI plans, plus generated module/preset reference | `schemas/`, `docs/reference/modules.md`, `scripts/schemas.py` |
| Claims to confirm (prices, counts, ratings, hours, time promises, free offers, phone numbers, absolutes) | `scripts/claims.py` |
| Shared scaffold core and provenance receipt | `scripts/scaffold_core.py` |
| Sibling output locking service | `scripts/output_lock.py` |
| Site state, freshness, and content review verification | `scripts/site_state.py`, `scripts/test_ready.py` |
| AI brief-to-plan drafting (Claude API) | `scripts/draft_plan.py` |
| One command: brief to checked client copy | `scripts/factory_run.py` |
| MCP server for agents (registered in `.mcp.json`) | `scripts/mcp_server.py` |
| Eval harness for AI drafts, with test briefs | `scripts/eval_plans.py`, `evals/` |
| Handover report | `scripts/handover.py` |
| Visual regression screenshots (local) | `scripts/visual_check.cjs` |
| Color palettes and contrast check | `data/palettes.json`, `scripts/contrast.py` |
| Font pairings (self-hosted, with licenses) | `data/fonts.json`, `static/fonts/` |
| Client copies, including guided setup | `scripts/new_site.py` |
| Link, anchor, and mailto/tel tests | `scripts/test_links.py` |
| Manual preview deploys | `.github/workflows/preview.yml` |

## AI and agent tools

These tools let an AI assistant, or a person, go from a client brief to a checked draft site without inventing facts. Every draft keeps `noindex` on, the form off, and each unknown marked "To be confirmed". A public build fails while any placeholder remains.

| Task | Command |
| --- | --- |
| Draft a page plan from a brief (a paid API call, and one more if the draft has to be repaired) | `python3 scripts/draft_plan.py brief.md -o plan.json` |
| Brief (or plan) to a built client copy | `python3 scripts/factory_run.py brief.md ../client` or `--plan plan.json` |
| Claims the business must confirm | `python3 scripts/claims.py` (`--strict` in CI) |
| Machine-readable results | add `--json` to `factory.py`, `build.py`, or `check_site.py` |
| Score AI drafts | `python3 scripts/eval_plans.py` (free, saved drafts) or `--live` (paid) |
| Handover report | `python3 scripts/handover.py --build` |
| Screenshot comparison | `node scripts/visual_check.cjs --update`, then `node scripts/visual_check.cjs` |

- **Claude API:** `draft_plan.py` uses `claude-opus-5-5` with structured output that must match `schemas/plan.schema.json`. Install the SDK into a project `.venv` (`python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt`, then `source .venv/bin/activate`); `scripts/doctor.py` says which install works on this machine. Set `ANTHROPIC_API_KEY`, or log in with `ant auth login`. A declined request retries on Anthropic's recommended fallback model (`fallbacks: "default"`). Each run prints the token counts and the model that answered; `eval_plans.py --live` saves them in its report.
- **MCP:** Claude Code loads `scripts/mcp_server.py` from `.mcp.json`. Tools: `list_modules`, `list_presets`, `get_preset`, `get_schema`, `validate_preset`, `check_claims`, `compile_plan`, `build_site`, `check_site`, `set_facts`, `status`, `stage_site`, `create_client_site`, and `draft_plan`. `create_client_site` accepts a preset slug, a validated preset object, or a planner export; `build_site`, `check_site`, `set_facts`, `status`, and `stage_site` take an optional `site` folder so one session can drive a client copy this factory made; any other folder is refused. `stage_site` (public) and `draft_plan` (paid) are switched off until a person starts the server with `WF_ALLOW`; see [what agents may run](docs/operator-guide.md#what-agents-may-run). The tool descriptions name any side effect. None of them commit, deploy a live site, or turn on a form.
- **Approving claims:** once the business confirms a claim, add its text to the preset's `approved_claims`. Client copies start with none.
- **Schemas:** after editing `data/modules.json`, `data/tones.json`, presets, palettes, or fonts, run `python3 scripts/schemas.py`. CI fails when the schema files or `docs/reference/modules.md` are out of date.

## Build and preview

Requires Python 3.11+ for helper scripts, **Hugo Extended 0.166.0**, and **Dart Sass 1.104.1**. Node is optional and used only for browser/Lighthouse checks.

1. Run `python3 scripts/setup.py`. It installs the pinned [Hugo Extended](https://github.com/gohugoio/hugo/releases/tag/v0.166.0) and [Dart Sass](https://github.com/sass/dart-sass/releases/tag/1.104.1) into the ignored `.tools/` folder, after checking each release's SHA-256 digest. On macOS it unpacks Hugo's official `.pkg` with `pkgutil` and never runs the installer. It skips a tool already in `.tools/`, and skips Hugo when the one on PATH is already the pinned Extended build. Each install is also kept in `~/.cache/website-factory` (hard-linked, so no extra disk), so setup in the next client copy takes seconds and needs no download.
2. Automatic setup supports macOS/Linux arm64/x64. Windows users should put the pinned `hugo` (Extended) and standalone `sass` commands on PATH.
3. Run these commands from the project folder:

```sh
python3 scripts/setup.py       # Pinned Hugo and Dart Sass into .tools/; skips what is already there
python3 scripts/build.py       # Validates, builds, and checks isolated output before replacing generated files
python3 scripts/check_site.py  # Fast generated-output checks
python3 scripts/build.py --serve --port 1313
# Open http://127.0.0.1:1313/ for the agency site.
# Internal workshop: python3 scripts/build.py --workshop --serve --port 1314
```

The helper scripts also work when called by absolute path from another directory. They find the project relative to their own location. The build helper prefers the private Hugo and Dart Sass in `.tools/` over system copies and a writable temporary Hugo cache. It does not download tools or install anything implicitly.

`--serve` serves verified generated output on loopback with the built `_headers` security block (including CSP) and the site's 404 page. Rebuild after edits; it is not a live-reload server. Prefer the helper for client builds because it applies page selection, validates links, and reconciles removed routes. Direct Hugo commands bypass that selection and output-checking workflow. If using the private tools, first run `export PATH="$PWD/.tools/hugo:$PWD/.tools/dart-sass:$PATH"`. In restricted environments, also set `HUGO_CACHEDIR` to a writable absolute temporary directory.

## Create a client copy

The easiest way is guided setup. It asks for the name, the folder, the preset, the pages (which to keep, in menu order), the colors, and the fonts, one question at a time. Each choice is a lettered list or a short typed answer, a page set that would break a link is explained and asked again, and nothing is created until you confirm the summary:

```sh
python3 scripts/new_site.py --guided
```

Or pass everything at once:

```sh
python3 scripts/new_site.py ../cedar-studio --name "Cedar Studio" --preset contractor --palette terracotta --fonts warm
# A long name that would push page titles past 60 characters needs a short one for titles:
#   --name "Northside Family Dental and Orthodontic Care Group" --short-name "Northside Dental"
cd ../cedar-studio
python3 scripts/setup.py
python3 scripts/build.py
python3 scripts/check_site.py
```

The destination parent must exist; the destination itself must not. Existing files are never overwritten. Copies inside the source project and source symlinks are rejected. Source templates, assets, content, data, scripts, pinned QA dependencies, a push verification workflow (`.github/workflows/check.yml`), and current starter instructions are copied. `.tools`, `node_modules`, generated output, historical reports, old acceptance claims, and `.git` are not copied.

The new name appears in the header, footer, page titles, structured data, and generated social card. The default email becomes `hello@example.invalid`. The selected composition, service choices, and initial accent follow the preset. Remaining copy and sample details are fictional until you deliberately replace them. The CLI does not invent real business facts or claim a client-ready content rewrite. Each copy starts at `example.invalid`, with form delivery disabled and `noindex` retained.

## Content and brand configuration

| Edit | File |
| --- | --- |
| Business name, optional `short_name` (for `<title>` tags under 60 chars), wordmark, `logo`, contact details, navigation, footer, CTA, font, light/dark palette, social-card text | `data/site.yaml` |
| Visible headings, introductions, section content and order | `data/presets/<preset>.json` |
| Browser titles and meta descriptions | `pages` in the selected preset JSON (`title`, optional `seo_title`, `description`); detail pages use their own Markdown |
| Contact budget choices, currency hint, and form wording (thank-you copy in `content/contact/received.md`) | `data/contact.yaml` |
| Contact form service choices | the preset's `services` section (shared with the Services page) |
| Pricing and comparison sections | Selected preset JSON |
| FAQ sections | Selected preset JSON |
| Workshop examples of every module | `data/examples.json` (master only) |
| Process steps and variants | Selected preset JSON |
| Case-study copy, images, scores, LCP, page weights | `content/work/*.md` |

- Use plain text in YAML values; templates escape content.
- Preserve YAML indentation.
- Theme values use six-digit hex colors.
- Fonts are self-hosted `static/fonts/*.woff2` files, each with an `OFL-<name>.txt` license beside it.
- `data/site.yaml` sets a body font and an optional heading font, each with its weight range and a `serif` or `sans-serif` fallback, plus heading letter spacing.
- `data/fonts.json` holds five ready pairings (modern, editorial, warm, friendly, readable).
- Start a copy with one using `--fonts NAME`; the copy keeps only the font files it uses.
- Validation fails on a missing file or license, and the output check fails if a page preloads more than 90 KB of fonts.
- Changing colors or fonts requires fresh contrast/layout/budget checks; a valid color string alone is not an accessibility guarantee.

Hugo passes theme values to Dart Sass through `hugo:vars`, compiles `@use` modules, minifies and fingerprints the stylesheet, and adds SRI. Font preloads and CSS URLs follow the base URL's path. Spacing, layout widths, and breakpoints remain developer-owned Sass tokens. A client's logo goes in `assets/images/`, named by `logo: "images/<file>"` in `data/site.yaml`; it becomes the header mark and the tab icon. Without one, the header shows the name and the tab shows its first letter. The factory mark belongs to 258 Web Co. only. The hero illustration in `partials/hero-art.html` is reusable artwork; replace it when a client has its own. The social-card background is `assets/images/social-base.png`; text is generated at build time.

Add a case study by copying an existing `content/work/*.md` file and updating its unique filename, metadata, `image`, `alt`, `metric_label`, and all six `metrics` fields. Put the image in `assets/images/`; Hugo produces WebP srcsets and JPEG fallbacks. Keep sample disclaimers until results are backed by real evidence.

## Local quality checks

The Python checks need no package installation, except `test_ai.py` (the `anthropic` SDK from `requirements-dev.txt`). They fail with a nonzero exit code for build warnings, missing links/assets, duplicate metadata, unexpected robots/noindex state, incorrect H1 counts, or oversized compressed CSS/JS bundles.

```sh
python3 scripts/doctor.py     # is this machine set up? one fix per problem
python3 scripts/smoke.py URL --form on   # after a deploy: read-only checks that the live site is the release you meant (sends no form)
npm run verify                 # the fast CI gates on a clean copy (what a commit would contain, no ignored files); browser checks stay in CI
python3 scripts/build.py
python3 scripts/check_site.py
python3 scripts/test_factory.py
python3 scripts/test_starter.py
python3 scripts/test_from_plan.py
python3 scripts/test_plan_fidelity.py
python3 scripts/test_enquiries.py
python3 scripts/test_schemas.py    # schemas and --json reports
python3 scripts/test_claims.py
python3 scripts/test_ai.py         # AI drafting against a local stand-in API
python3 scripts/test_mcp.py
python3 scripts/test_evals.py
python3 scripts/test_handover.py
python3 scripts/test_library.py    # palettes, fonts, outside form services, Turnstile, llms.txt
python3 scripts/test_links.py      # anchors, deep links, mailto/tel links
python3 scripts/contrast.py
node scripts/test_contact_endpoint.mjs
sh scripts/check_contact.sh
# Or run all unit/contract tests at once (once: python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt):
source .venv/bin/activate   # plain python3 needs this; .venv is found without it by the MCP server and by ./wf
npm test
# Lint for real mistakes:
npm run lint
```

The focused starter test creates an isolated temporary client copy, changes branding and metrics, builds it under a subpath, checks its output, and deliberately introduces a broken link to prove the checker fails. It also verifies refusal to overwrite an existing destination. Temporary output is removed after the test.

Optional browser tooling uses pinned dependencies and a lockfile:

```sh
npm ci
npx playwright install chromium
```

The browser checks serve the built output themselves on a free local port, with the same security headers as `static/_headers`, so a blocked inline style or script fails the check. Build first (`python3 scripts/build.py`, plus `--workshop` for the last four):

```sh
npm run check:browser
node scripts/check_turnstile.cjs
node scripts/check_workshop.cjs
node scripts/check_components.cjs
node scripts/check_workflow.cjs
node scripts/check_planner_fidelity.cjs   # or npm run check:planner-fidelity
```

Set `PREVIEW_URL` to check an already-running server instead. Lighthouse needs a server of its own; serve **production output**, not a development server:

```sh
python3 -m http.server 14722 --bind 127.0.0.1 --directory public
npm run audit -- http://127.0.0.1:14722/   # in another terminal
```

CI runs all browser checks on every push and pull request.

The standard browser and Lighthouse commands discover every generated `index.html`, including renamed/new case studies and the contact receipt page, and return nonzero on failure. Browser checks cover axe WCAG A/AA, one H1, `noindex`, light/dark modes, and widths 320/600/900/1200. Lighthouse checks Performance >=95, Accessibility 100, LCP <1.5 s, CLS <0.05, and Home <150 KB / <=10 requests. `CHECK_PATHS` or `AUDIT_PATHS` can limit a run, e.g. `CHECK_PATHS='["/","/pricing/"]'`. Use `SITE_OUTPUT` for an alternate build directory and `CHROME_PATH` for an existing Chrome binary. Reports are written under this project's ignored `reports/` directory, independent of the caller's working directory.

Automated checks do not establish manual keyboard, screen-reader, field INP, live form delivery, or production-host acceptance. Old demo scores are historical evidence, not inherited client guarantees.

## Hosting and forms

The generated site can be served by any static host. `wrangler.toml` is an optional, pinned Cloudflare Pages recipe; the deployment URL sets canonical URLs. It neither deploys nor connects an account. `_headers` is a Cloudflare/Netlify-style header file enforcing strict security defaults including CSP, clickjacking prevention, `Strict-Transport-Security: max-age=31536000` (this address only, so an older http-only subdomain on a client's domain keeps working), and `no-store`/`noindex` rules for internal build inventories. Cloudflare Pages middleware (`functions/_middleware.js`) returns 404 for `/.factory-build.json` and hidden dotfiles, except the public `/.well-known/` folder. `wrangler.toml` declares the `ENQUIRY` KV namespace. Compression, HTTPS, cache headers, and CSP must be verified at the actual host.

- The default **form backend is a Cloudflare Pages Function** (`functions/api/contact.js`).
- On another host, set `params.formAction` in `hugo.toml` (or `HUGO_PARAMS_FORMACTION`) to an outside form service's `https://` address.
- The service should answer the form's JSON request with `{"ok": true}`; Formspree does.
- The build adds that one origin to the built CSP, and the form notice names the service.
- If the site has a privacy page, update it to name the service too.
- Set `HUGO_PARAMS_FORMENABLED=true` only after the owner authorizes deployment and binds `ENQUIRY` (KV).
- Rendering the form does not open the endpoint: it accepts a submission only when the deployment sets `ENQUIRY_ENABLED = "true"` and someone would be told about it (the email settings or `NOTIFICATION_WEBHOOK`; a store alone needs an explicit `STORE_ONLY = "true"`, read with `./wf inbox`), and it acknowledges receipt only after the durable write succeeds — a failed write is a 502 for both the JavaScript and no-JavaScript paths, never a receipt page.
- Stored submissions set a 90-day retention TTL (`expirationTtl`), each client IP gets a best-effort limit of 5 submissions per 10 minutes (salted with `RATE_LIMIT_SALT` secret to prevent IP hash reversal; KV updates are not instant, so a fast burst can exceed it), streamed request bodies are capped at 64 KB counting received bytes directly (parsed into `FormData` using web-standard `Blob` chunks), and alerts can be sent to `NOTIFICATION_WEBHOOK`; a webhook that answers with an error or takes more than 10 seconds counts as a failed delivery.
- With no binding or no explicit intake the endpoint returns 503 and accepts nothing.
- `wrangler.toml` defaults to `ENQUIRY_ENABLED = "false"` to keep intake safely disabled in source control until explicitly configured.
- CI verification in `.github/workflows/deploy.yml` runs `sh scripts/check_contact.sh` as an automated integration gate on push and PR, while production deployment is strictly gated behind manual owner authorization (`workflow_dispatch`).
- Its **Accept enquiries** input switches the rendered form and `ENQUIRY_ENABLED` on together, in the workflow's own checkout, and the job fails if they disagree, so a live form is never built against a closed endpoint.
- A scaffolded client copy inherits neither: its `wrangler.toml` is generated unconfigured, with no namespace id, bucket, or notification address from this project, and its `hugo.toml` starts with `turnstileSiteKey` empty.
- The contact form stores enquiries in KV, can email each enquiry via Cloudflare Email Sending's REST API when its four settings (`CF_ACCOUNT_ID`, `CF_EMAIL_TOKEN`, `EMAIL_FROM`, `EMAIL_TO`) are set, and can alert a `NOTIFICATION_WEBHOOK`.
- When the selected preset has a `privacy` page, the footer and the enabled form link to it.
- Step-by-step account setup, including the domain, the enquiry store, notification email, and Turnstile, is in [docs/cloudflare-setup.md](docs/cloudflare-setup.md).
- Verify the endpoint before enabling it with `sh scripts/check_contact.sh`, which builds a form-enabled site, serves it with `wrangler pages dev` against a local KV binding, and exercises the accepted, stored, redirected, rejected, rate-limited, spam-checked, unconfigured, and bindings-without-intake paths.
- It deploys nothing and needs no Cloudflare account.
- `node scripts/test_contact_endpoint.mjs` covers offline verification: storage errors, notification errors, Turnstile verification and fail-closed handling, unopened intake, retention TTL, IP rate limiting, streamed 64 KB payload byte caps, and webhook failure handling.
- Cloudflare Turnstile is an optional spam check, off until the `TURNSTILE_SECRET` secret and `turnstileSiteKey` are both set (setup guide, step 5c).
- It accepts only a check solved on this site's own contact form.
- `node scripts/check_turnstile.cjs` tests it in a browser, along with the contact-form error wording (which mentions listed contact details only when `data/site.yaml` lists an email or phone).
- Visitor-facing pages, form copy, errors, and email subjects use "inquiry", while stored KV keys, settings, and CLI commands keep "enquiry" so existing messages continue to load.
- The enabled form uses a same-origin HTML POST with a honeypot; optional small JavaScript provides status and retains input on failure.
- No-JavaScript error handling depends on the host.

No inbox or account is configured. No form test is sent by the local checks. Test both submission paths with synthetic data only after explicit authorization, and verify actual receipt rather than trusting the success page. Do not enable indexing, use the fictional domain, or replace sample claims with unsupported claims.

## Source control and handover

The scripts do not initialize Git, stage, commit, push, or publish. `.gitignore` excludes local tools, dependencies, reports, build output, and caches. The owner controls repository setup and publication.

Read `docs/starter-guide.md` for the client handover sequence and `docs/acceptance.md` for this instance's evidence. The original reference workspace also retains its historical brief and build decisions; new client copies receive current starter documentation only.
