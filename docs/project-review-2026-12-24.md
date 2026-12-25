# Project review, 2026-12-24

Reviewed at `9f496cc` on `main`. Working tree clean. Nothing in the code was changed.

**How to read this.** Each item has an ID, so you can say "do L1". Items marked **(2×)** were
checked a second time by hand. The rest were confirmed by one reviewer reading the code path;
items marked *plausible* were not reproduced. Severity is High, Med, or Low.

---

## 1. Where it stands

**What it is.** A Hugo site factory. A brief becomes a page plan, the plan becomes a preset,
the preset becomes a fast static site. One master, 39 section families, 117 layouts, 12 presets.

**What passed today.**

- Build, site check, strict claims, lint, the 28-file test suite, and the clean-copy verify run.
- No secrets in the tree or in 163 commits of history (pattern scan).

**What is true in the world.**

- The live site is 28 commits behind `main`. Last deploy: 2026-12-03 from `400b54c`.
- The live contact form is on. Live email has never been sent. 34 messages sat unread and
  their stored copies began expiring on 2026-12-22.
- No real client has gone through the loop. No real model draft has ever been scored.
- The owner review is stale: 284 fields show as changed since 2026-12-03.

**The straight read.** The engineering is careful and the gates are real. The proof is missing.
The tool has been hardened for five things that have never happened: a live email send, a real
client, a real package handover, a real upgrade, and a real AI draft. The roadmap already says
"finish the brief-to-handover cycle with real projects before expanding." This review agrees.
The gap between this and an exceptional agency tool is not more modules. It is the first three
batches below, then one client.

**Connection to the instincts file.** Trap 1 (building for a series that never arrives) and
Trap 2 (the toolchain as a buffer) both fit a plan that adds agency features before client one.
Section 5 is sorted with that in mind: each proposal says what it needs first.

---

## 2. Git state

- **No uncommitted changes, no stashes, nothing unpushed.** There is no working diff to review.
- `NEXT.md` said the package work and "overnight changes" were uncommitted. They landed in
  `4aebcde`..`9f496cc`. Fixed in `NEXT.md` as part of this review.
- Two stale lock files sit in the root from 2026-10-03 (`.factory-build-*.lock`, ignored).
- `enquiries.csv` is in the root: ignored, untracked, never in history, mode 0644. See L5.

---

## 3. Corrections

### Batch L — leads and the live site (do first)

**Status, 2026-12-24:** fixed on `main`, not yet released. See the changelog, "Lead Safety".
Left for the owner: turn Turnstile on or cut its sentence from the privacy page (L5), add a
Cloudflare rate rule on `POST /api/contact` (L2), and add a protected `production` environment
in GitHub (L6).

| ID | Sev | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| L1 **(2×)** | High | `functions/api/contact.js:97`, `:200-209` | The form accepts and stores a message with no notifier set. A failed notice is only a `console.warn`. This is how 34 messages went unread. | Refuse intake unless a notifier is set, or `STORE_ONLY="true"` is explicit. On a failed notice, write an `undelivered:` key. Make `./wf status` and `./wf care` show stored count and oldest age. |
| L2 **(2×)** | High | `contact.js:126-143`, `:168-170` | The rate counter writes to KV before validation and before the spam check. It keys on the full IPv6 address. A store failure returns 502 without trying email. A script can burn the daily KV write quota and close the form until midnight UTC. (Quota figure to confirm for the plan in use.) | Move the limiter below validation and Turnstile. Key IPv6 by /64. Fall through to email when the store fails. Add a Cloudflare rate rule on `POST /api/contact`. Turn Turnstile on. |
| L3 **(2×)** | Med | `layouts/partials/contact-form.html:19`, `contact.js:124` | The honeypot field is named `website`. Autofill can fill it. The visitor sees "Thank you" and nothing is stored. *Plausible.* | Rename the field to something autofill ignores. |
| L4 | Med | `scripts/smoke.py:70-77`, `deploy.yml:182`, `scripts/package.py:68,311` | No check can tell intake is closed or broken. A packaged site can go live with the form built on and the endpoint off. | Have the 405 answer carry `x-intake: open\|closed`. Assert it in `smoke.py`. Run smoke with `--form on` in the workflow. |
| L5 **(2×)** | Med | `data/presets/258webco.json:533,537` | The privacy page says Turnstile checks visitors. It is not on. It says stored copies are deleted at 90 days, but `enquiries.csv` in the repo root outlives them. | Make the Turnstile sentence true or cut it. Export to a 0600 file outside the repo. Have `./wf status` flag any `enquiries*.csv` in the root. |
| L6 **(2×)** | Med | `deploy.yml:96`, `:179` | A production release can be dispatched from any branch. No protected environment. | Add `github.ref == 'refs/heads/main'`, `--branch=main`, and `environment: production` with a reviewer. |
| L7 **(2×)** | High | `static/_headers:8-15` | Asset blocks set `Cache-Control` without detaching the one in `/*`. Cloudflare joins them, so fingerprinted CSS and JS revalidate on every visit. Not checked on the live header. | Add `! Cache-Control` as the first line of each asset block. Teach the local preview to apply path blocks and assert one `max-age`. |
| L8 **(2×)** | High | `layouts/partials/head.html:13`, all 12 presets | The home title is "Home — 258 Web Co." on the live site and on every client site. `seo_title` is not in the schema, so agents never learn it exists. | Default home to `name — tagline`. Add `seo_title` to the page schema. Fail an indexable build whose home title is "Home". |

### Batch A — every AI draft is worse than it should be

**Status, 2026-12-24:** A1–A6 fixed on `main`, tested against the local stand-in only. See the
changelog, "Honest Drafts". The grounding check covers numbers, not names. A7–A13 are open.

| ID | Sev | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| A1 **(2×)** | High | `scripts/from_plan.py:375-380`, `:408` | One `body` string fills both `intro` and `items`. The contact section shows its lines twice. About shows its paragraph twice. | Add `intro` and `items[]` to the plan schema and pass them through. |
| A2 | High | `scripts/schemas.py:114-115`, `from_plan.py:433-457` | The plan schema gives a section five strings. The contract needs more. `notice`, `value`, `when`, `place` are always "To be confirmed". No palette, font, tone, or contact mode. Every AI site is yellow with default fonts. | Generate plan fields from the module contract. Add the top-level enums the compiler already accepts. |
| A3 **(2×)** | High | `from_plan.py:226,295,378` | The model's planning notes (`goal`, `purpose`) become the public meta descriptions and hero text. | Add visitor-facing `description` and `seo_title` per page. Keep `purpose` internal. |
| A4 | High | `scripts/claims.py:27-39` | The claims net is narrow. In a probe, 18 of 19 common invented claims passed: "Open 24/7", "Free estimates", "Twenty years of experience", a phone number. | Add rules for 24/7, same-day, free, spelled-out counts, time promises. Add a grounding check: every number and proper noun in a draft must appear in the brief. |
| A5 | High | `scripts/stage.py:60-95`, `scripts/mcp_server.py:126-128` | Staging has no content gate. An agent can take a brief to a public link with unreviewed AI copy. | `stage()` calls `site_state.readiness`, refuses open claims unless `--draft`, and adds a visible "Draft, not approved" banner. |
| A6 | High | `scripts/draft_plan.py:116-118`, `scripts/factory_run.py:55-60` | No repair loop. A paid draft that fails validation just ends. The model is never told the 8-line item cap. | One bounded retry that feeds back the coded errors. Put the cap in the prompt. |
| A7 **(2×)** | Med | `draft_plan.py:27` | The model is pinned to `claude-opus-5-5` in code. Current is `claude-opus-5-6`. Three callers and a test literal each repeat it. | One `WF_DRAFT_MODEL` setting, threaded through all callers. Handle a schema-enforcement stop on upgrade. |
| A8 | Med | `draft_plan.py:31-46` | The brief is not marked as data. Injected text can land in copy. (Markup and link injection are blocked.) | Wrap the brief in tags with a "data, not instructions" line. Add an injection brief to evals. |
| A9 | Med | `evals/`, `scripts/eval_plans.py:53-75` | One hand-made recording. Three briefs. The rubric also searches the model's own fact list, so echoing a fact passes. | Fix the rubric to grade page copy only. Then one approved live run of 3 calls, committed. |
| A10 | Med | `draft_plan.py:75-87` | Non-streaming call, default 600 s timeout. The MCP loop blocks. The truncation message blames the brief. | Stream, set `timeout=180`, raise `max_tokens`, name the flag in the error. |
| A11 | Med | `scripts/site_state.py:119-157`, `scripts/wf.py:291-318` | The review ledger stores hashes only. Of 284 "changed" fields, 276 are new paths and 62 carry text already approved elsewhere. `status` shows paths, not text. Approve is all or nothing. | Store reviewed text. `./wf review` groups by page with old → new. Carry approval for same-text moves. `./wf approve --page NAME`. |
| A12 | Med | `draft_plan.py:102-104`, `factory_run.py:108-112` | Tests write into the real `reports/drafts/` (259 stand-in files). After a failed call the same command dies on `FileExistsError`. | Name files by time and source. `WF_DRAFTS_DIR` for tests. Clean up on failure. |
| A13 | Low | `draft_plan.py:169` | Cost is token counts, CLI only. No dollars, no per-client ledger. | Append one line per call to `reports/usage.jsonl`. `./wf cost`. |

### Batch F — factory correctness

**Status, 2026-12-24:** F1–F17 fixed on `main`. See the changelog, "Factory Correctness". F4 took the smaller fix (guarded text edits); R1 is still open. F15 leaves `package.json`, `.gitignore` and the workflow file uncompared, and says so.

| ID | Sev | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| F1 **(2×)** | High | `scripts/factory.py:78-86` | Only schema errors containing `': expected '` are kept. Missing fields, empty strings, and unknown keys pass on the CLI and build path. The MCP validator catches them, so the two disagree. A preset with `"name": ""` makes `rename()` insert the client name between every character. | Keep all shape errors. Add a test for each kind. |
| F2 **(2×)** | High | `scripts/site_state.py:112`, `data/site.yaml:43,44,76` | Sample wording in `site.yaml` passes the release gate. A client's public build can ship "Sample project. This client is fictional." | Reset those keys in `apply_preset`. Apply the `FICTIONAL` rule to `site.yaml` lines too. |
| F3 | Med | `scripts/report.py:20-65`, `scripts/build.py:199-234` | `--json` codes are guessed by regex over prose. "Content review is missing or stale" comes out as `OUTPUT_REFERENCE_BROKEN`. Most release failures are plain `ERROR`. | Raise a coded `Issue` at the source. Keep the regex as a fallback only. |
| F4 | Med | `factory.py:589-597` and five other places | `site.yaml` is edited with regex. A blank line inside a block corrupts it. A missing key is a silent no-op. | Smallest: assert one match and a clean block end, else raise. Better: see R1. |
| F5 | Med | `scripts/client_docs.py:78-79`, `scripts/new_site.py:265-268` | Client copies get four guides that are each overwritten with the README text. | Ship the real guides, or ship one README. |
| F6 | Med | `from_plan.py:328` | A starter anchor is applied to every same-kind section. Two FAQs on one page make the plan fail to compile. | Apply it to the first unanchored one only. |
| F7 | Med | `scripts/wf.py:289-290`, `site_state.py:135-136` | `./wf status` crashes with a traceback on the broken presets it should diagnose. | Validate first and print the errors. |
| F8 | Med | `factory.py:72-73` | Broken JSON is reported with no file name. | Catch per file. |
| F9 | Med | `scripts/scaffold_core.py:12-16` | Any folder named `resources` or `public`, at any depth, is dropped from a client copy. "Resources" is a common page name. *Plausible.* | Remove both from the nested exclude list. |
| F10 | Med | `scripts/claims.py:80-98` | Generated `_index.md` stubs are scanned but never rendered. A fixed preset can still be blocked by a stale stub. | Skip preset-page stubs in the scan. |
| F11 | Med | `scripts/eject.py:257` | An ejected copy freezes `_headers`. Turning Turnstile on later is silently blocked by the CSP. | Say so in the ejected guide with the exact lines. |
| F12 | Med | `factory.py:619-657` | A detail link without a trailing slash validates, then prunes its own page. | Normalise the slash. |
| F13 | Med | `from_plan.py:224,313-320` | The compiler invents unmarked copy and coerces silently: a default site description, a second hero turned into a CTA, an unknown variant swapped for the default. | Use "To be confirmed". Return a `changes[]` list and print it in the plan review. |
| F14 | Low | `from_plan.py:440`, `:84-92` | Item links default to `/contact/` when there is no contact page. "Mon - Fri" splits a title in the wrong place. | Reuse the fallback at line 385. Structured items (A1) remove the split. |
| F15 | Low | `scripts/upgrade.py:22-24,78` | Upgrade skips `package.json`, `.gitignore`, and the client workflow. It records HEAD even when the factory tree is dirty. It passes the recorded commit to git unchecked. | Record `dirty`, refuse `--write` on a dirty client, require a hex commit. |
| F16 | Low | `scripts/setup.py:120-124`, `new_site.py:51`, `site_state.py:54`, `wf.py:240-274` | Small ones: a wrong-version tool cached under the pinned name; a slug can end in a hyphen; the receipt reads `languageCode` but the config uses `locale`; `./wf new --help` prints the wrong help. | One-line fixes each. |
| F17 | Low | `scripts/handover.py:36-47`, `scripts/verify_review.py`, `layouts/partials/card.html`, `process.html`, `section.html` | Dead code. `verify_review.py` runs 14 of 25 test files and is superseded by `verify.py`. | Delete after a text search. |

### Batch W — front end and accessibility

**Status, 2026-12-25:** W1–W14 done. See the changelog, "Front End & Accessibility". Smaller fixes were taken for
W6 (the contact page is kept in step and checked; one facts object waits for R1), W10 (no IndexedDB) and W13 (the
class test only). Left out of W14: unused CSS, spare fonts, `lastmod`, and a social image per page. W15, and the
hero button that inner pages require but never show (W11), are look decisions for Ryan.

| ID | Sev | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| W1 | High | `layouts/partials/mark.html`, `static/favicon.svg` | Every client site carries the factory glyph as its logo and a yellow favicon. | Add `site.logo` with a text fallback. Generate the favicon from theme colors. |
| W2 | High | `assets/scss/pages/_factory.scss:354-367` | In dark mode the focus ring on the CTA band is about 1.1:1. Keyboard focus is invisible on client sites. (Computed, not viewed.) | Set the ring to ink on the band. Add the pair to `contrast.py`. |
| W3 | High | `assets/js/workflow/main.js:204-320` | The planner cannot delete, duplicate, or rename a project. The only way to free space is to clear all data. | Add delete (offer an export first) and duplicate. |
| W4 | Med | `assets/js/workflow/views.js:221-241` | Every re-render drops keyboard focus to the page body. | Record and restore focus. |
| W5 | Med | `head.html:104-137` | Structured data is on the home page only, as one bare node. No FAQ, Service, Breadcrumb, Menu, or Event data. | Move it to a `schema.html` partial. Derive each type from the modules a page uses. |
| W6 | Med | `footer.html:10-12`, `head.html:113-131`, presets | Hours, address, and phone live in three places and can disagree. | One `business` facts object feeds the footer, the schema, and the modules. |
| W7 | Med | `layouts/partials/factory/module.html:32`, `practical.html`, `project-brief.html` | Visitor-facing strings are hard-coded. The comparison table says "Compare example scopes". The project brief asks about "slope, utilities" on every vertical. | Move strings to `data/strings.yaml` with preset overrides. |
| W8 | Med | `practical.html:23` | An item with a `url` but no `link_label` renders an empty link. | Use the existing `collection-link.html` fallback. |
| W9 | Med | `_factory.scss:851-857`, `assets/js/project-brief.js:67` | Project-brief field borders fail contrast. Focus is lost after "Prepare brief" when no email is set. | Use `--muted`. Focus the result heading. |
| W10 | Med | `assets/js/workflow/state.js:36-89` | The planner writes the whole database on every keystroke. All projects share one storage key with a failure mode that turns saving off for the session. | Debounce saves. One record per project in IndexedDB. |
| W11 | Med | `data/modules.json` vs `module.html` | The contract and the templates disagree. Twelve fields are rendered but undeclared. Hero `action` is required but never shown on inner pages. | Add `optional` fields per module and generate the schema from them. |
| W12 | Med | `layouts/partials/nav.html:3` | Nav silently drops anchors and outside links. One-page creator sites get a nav of only "Home". | Resolve `path#fragment`, allow `https://`, error on unresolved. |
| W13 | Low | `_factory.scss` | 228 pixel literals and no spacing tokens. The brand layer overrides about 45 master selectors by source order. | Map to tokens. Have the brand set custom properties only. Test that each brand selector exists in the compiled CSS. |
| W14 | Low | various | `/contact/received/` is indexable. Help text is 10.4px. About 65% of `main.css` is unused by the live site. Fonts for all five pairings ship. No `lastmod`. One social image for all pages. | Each is a small, separate fix. |
| W15 | Low | `data/modules.json` | 49 of 117 variants share identical markup with a sibling. | Call them layout options, or give third variants real structure. |

### Batch S — security and delivery

**Status, 2026-12-25:** S1–S8 done. See the changelog, "Security & Delivery". Choices made: S1 asks DNS, not
Cloudflare, so a record that points nowhere is not seen. S3 pins Wrangler but adds no lockfile. S6 drops
`includeSubDomains` everywhere, 258webco.com included. S8: the files are clean, but older public commits and most
commit author lines still show the address. Rewriting history is Ryan's decision.

| ID | Sev | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| S1 | High | `scripts/stage.py:85-91` | Wrangler run without a terminal overrides existing DNS records and custom domains. Only seven names are reserved. A client named "shop" could replace a real record. *Trigger plausible.* | Refuse when the host exists and is not already `stage-<label>`. |
| S2 | Med | `scripts/mcp_server.py:44-57,126-128,237` | The MCP server runs `scripts/build.py` from any folder with two marker files. `stage_site` and `draft_plan` are gated only by a sentence. Every tool claims to be non-destructive. | Limit `site` to folders this factory made. Gate staging and paid drafting behind an opt-in. Fix the hints. |
| S3 | Med | `scripts/package.py:330,334` | A packaged site has no version stamp, no pinned Wrangler, and no logs. A fix can never reach it. | Stamp the factory commit. Emit a pinned `package.json`. Add `[observability]`. Keep a local register of who got what. |
| S4 | Med | `scripts/stage.py:50-57` | Staging sites are never removed. Ownership lives in one ignored file that backups skip. | `./wf stage --list` and `./wf unstage`. Back the register up. |
| S5 | Med | `deploy.yml:29-37` | The verify job has no `permissions` block and keeps the checkout token. | `permissions: contents: read`, `persist-credentials: false`. |
| S6 | Med | `static/_headers:6` | HSTS with `includeSubDomains` ships to client domains. An old HTTP-only subdomain breaks for a year. *Plausible.* | Drop it for client builds, or add a handover check. |
| S7 | Low | `.gitignore`, `deploy.yml:39-43`, `scripts/stage.py:36` | `.dev.vars` and `.wrangler/` are not ignored. Hugo in CI is not checksum-verified. Wrangler runs through `npx --yes` with no lockfile. Turnstile `action` and `hostname` are not checked. | Two ignore lines. Let `setup.py` install Hugo. Add Wrangler to `devDependencies`. One comparison. |
| S8 | Low | `docs/cloudflare-setup.md:165` | A personal email address is committed in a tracked doc. | Replace with a placeholder. |

### Batch D — docs

Counts and versions in the docs are right. The problems are staleness, repeats, and size:
39 files, about 6,200 lines.

| ID | Sev | Where | Problem | Fix |
| --- | --- | --- | --- | --- |
| D1 | Med | `README.md:3-5` | Says the live site has not been deployed since October. | Delete the paragraph. |
| D2 | Med | `scripts/mcp_server.py:11,190` | Describes the staging link as `<preset>.258webco.com`. It is the client name. | Fix the text. |
| D3 | Med | five places | The client loop is told five times. Deploy is told four times. There are three file maps. | One of each. See the tree below. |
| D4 | Med | `HAPPY-PATH.md`, `operator-guide.md`, `plan-workers-hosting.md` | No doc says when to use stage, Pages, eject, or package. HAPPY-PATH ejects every client, then upgrades the copy. Workers is "undecided" but two commands already deploy Workers. | One delivery decision table. |
| D5 | Med | `AGENTS.md:106`, `CLAUDE.md:3-46` | The GitNexus block is loaded twice. Its counts are stale and the index is five commits behind. | Reduce `CLAUDE.md` to `@AGENTS.md`. Drop counts from prose. Reindex. |
| D6 | Low | `operator-guide.md:5,190-193,295`, `acceptance.md:6-20`, `101-ways…:36` | October leftovers. "Current" evidence dated 2026-10-14. Python 3.9 stated; the floor is 3.11. | Delete or re-date. |
| D7 | Low | `roadmap.md:10-18`, `README.md:347` | Bullets of 120 to 239 words. One 541-word paragraph. This breaks the project's own style rule. | Cut the baseline from the roadmap. It is already in the changelog. |
| D8 | Low | `docs/project-review-2026-10-03.md`, hosting guide `:24,204` | 21 absolute-path links and two broken anchors. | Fix or archive. |
| D9 | Low | repo | No `LICENSE`. No quickstart. No glossary: preset, composition, and starter mean the same thing. | Add when a second person needs them. See P9. |

**Proposed doc tree** (39 files to about 25, with about 1,900 lines archived):

```
README.md        short: what it is, quickstart, link to the docs map
AGENTS.md  CLAUDE.md (@AGENTS.md only)  NEXT.md  CHANGELOG.md  SECURITY.md
roadmap.md       Open / Decided against / Non-goals only
docs/
  index.md
  operator-guide.md     ./wf reference and the one client loop
  delivery.md           stage / Pages / eject / package decision table
  shaping-a-site.md
  reference/            modules (generated), preset schema, MCP tools, error codes
  hosting/              studio site, client account, GoDaddy move
  selling/              brand/, 101-ways
  archive/              brief, 3 reviews, remediation, acceptance history, workers plan
```

### Batch R — architecture

| ID | Where | Problem | Fix |
| --- | --- | --- | --- |
| R1 | seven scripts | `site.yaml` is hand-parsed with regex in seven modules. This causes F4 and three smaller bugs. | Store it as `data/site.json`. Hugo reads JSON natively. Delete the regex layer. |
| R2 | `scripts/factory.py` | 899 lines, four jobs: validation, selection, YAML edits, scaffolding. | Split into `validate.py`, `selection.py`, `scaffold.py`. |
| R3 | `factory.py`, `schemas.py`, `report.py` | Two validators joined by a substring of an English sentence. Error identity lives in prose. | Coded errors at the source (F3). One validator calls the other. |
| R4 | `build.py`, `eject.py`, `factory.py`, `claims.py` | "What renders" is written four times. Destination safety is written five times with different rules. | One function each. |
| R5 | every client copy | Each client is a fork of about 40 scripts, kept in step by `upgrade.py`. Master-only tools ship to clients by a denylist. | Longer term: clients hold data only and the master builds them. Short term: switch to an allowlist. |
| R6 | CLI | `--json` exists in five scripts with three shapes. Exit codes mix 1 and 2. | One shape. One exit-code rule. |
| R7 | several | Author-specific values are hard-coded: the staging domain, schema URLs, sibling folders, sample image names. | One `data/agency.json`. Only worth doing if someone else will run this. See P9. |
| R8 | `test_claims.py`, `test_library.py`, `test_starter.py`, `test_mcp.py` | Found 2026-12-25. These tests touch the real project. They edit `consultant.json` and `hugo.toml` for a moment, add a preset, and leave a made-up client, "stage-co", in the real `reports/staging.json`. A run stopped midway leaves an edit behind, and the test files cannot all run side by side. | Work on a temporary copy, as `test_ready.py` does. Let the register's path be set, as `WF_DRAFTS_DIR` does for drafts. The register part was fixed with Batch S. |

---

## 4. What is solid

- **The release gate fails closed.** Noindex by default. Claims, placeholders, owner review,
  form and endpoint agreement, and the privacy page are all checked before Hugo runs.
- **The contact endpoint is careful.** Allow-listed fields, a real byte cap, no uploads,
  storage before acknowledgement, escaped errors.
- **Client copies inherit nothing.** Blank Wrangler config, form off, noindex on, approvals dropped.
- **Output publishing is safe.** Owned-file reconciliation, atomic replace, a lock outside the output.
- **The supply chain is pinned.** Actions by commit, tools by SHA-256, archives checked before unpacking.
- **No injection path from AI copy to markup.** No URL field in the AI schema. Nothing is marked safe.
- **Pages are light.** About 14 KB gzipped for the home page, with no outside requests.
- **Tests are broad and free.** About 265 test functions. The AI tests use a local stand-in.

---

## 5. Proposals: from careful to exceptional

Sorted by what each needs first. Every one stays local, static, and server-free.

**Needs nothing but the fixes above**

- **P1. Client questionnaire.** `./wf questions` turns every "To be confirmed" into an
  email-ready list for the client. This is the step every job stalls on.
- **P2. Page-by-page review.** `./wf review` shows old → new text by page (A11). Approval
  becomes a five-minute read, not a 284-item wall.
- **P3. Lead visibility.** Stored count and oldest age in `./wf status` and `./wf care` (L1).
- **P4. Local-business data done right.** One facts object, full structured data per page
  type, real logo and favicon (W1, W5, W6). This is what a small-business client is paying for.

**Needs the AI batch (A1–A6) first**

- **P5. Existing-site intake.** `scripts/intake_site.py URL` reads a client's current site
  and writes `brief.md` plus `facts.json`, with a source link per fact.
- **P6. Fact provenance.** Each drafted fact carries a quote from the brief. Code checks the
  quote exists. Unsupported facts go in the plan review.
- **P7. Revision from feedback.** `./wf revise ../client feedback.md` returns a patch limited
  to named sections, validates it, and shows the diff.
- **P8. Design and voice in the plan.** Palette, font pairing, and tone as plan fields. A
  `data/voice.json` fed to the prompt and enforced by a lint.

**Needs one real client first**

- **P9. Make it someone else's.** `data/agency.json`, a "make it yours" guide, a `LICENSE`, a
  quickstart, a glossary (R7, D9). Do not start this until client one is handed over. It is
  the largest item here and nothing has asked for it yet.
- **P10. Missing modules.** Reviews with source and date, gallery, team photos, logo images,
  a dated article type, menu sections, events with real dates. Pick from what the first
  clients actually ask for.
- **P11. Agent surface.** MCP tools to read and edit one section of a client copy, list design
  options, and screenshot a page. One client-loop skill in `.claude/skills/`.
- **P12. Eval depth.** 12 to 15 briefs across all presets, plus messy and injection cases, a
  committed baseline, and a cost ledger.

**Decide, do not build**

- **P13. Pages or Workers.** Two commands already deploy Workers. Pick one story and write
  the decision table (D4).
- **P14. Fork or data-only clients (R5).** The current model costs an upgrade run per client
  per fix. Worth a decision before client five, not before client one.

---

## 6. Suggested order

1. **Read the 34 messages.** Still the top of `NEXT.md`. No code needed.
2. **Batch L.** Stops lead loss and fixes the live title and caching. Then redeploy (owner only).
3. **Batch A, items A1–A6, plus F1 and F2.** These touch every AI draft and every client copy.
4. **One real client, timed from brief to handover.** Fix what it breaks.
5. **Batch D and the dead-code items.** Cheap, and it shrinks the surface.
6. **Everything else, chosen by what client one showed.**

## 7. Not verified

- Live headers on 258webco.com (L7 is from the source file and Cloudflare's documented join rule).
- The Workers Free KV write quota (L2).
- Wrangler's DNS override behaviour was read from the cached package, not exercised (S1).
- Browser checks were not run in this review. Contrast figures in W2 and W9 are computed.
- No paid call, deploy, or stage was made.
