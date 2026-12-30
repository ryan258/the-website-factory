# Changelog

All completed milestones, historical fixes, and major iterations for The Website Factory. For upcoming and active priorities, see [roadmap.md](roadmap.md).

## Milestones

### Finishing Pass (2026-12-29)

- **The eval rubric grades page copy only (review A9).** `mentions` and `no_invention` no longer read the model's own `facts`, `unknowns`, `goal` or page `purpose`. Listing a fact is not using it, and an honest "we do not know" is not an invention. The recorded baseline still waits on the first paid run.
- **Tests no longer write to the real project (review R8).** Four tests changed the master's `hugo.toml` and presets for a moment. They now work on a throwaway copy, so a run stopped midway leaves nothing behind.
- **Docs:** the 101-ways guide said Python 3.9. The floor is 3.11. Five long README paragraphs and six roadmap baseline bullets are now one sentence per bullet; no word was changed (review D7).
- **Checked, nothing to fix:** build, site check, tests, lint, strict claims, clean-copy verify, the browser checks, the contact and package checks, and a look at each kind of page in both editions at desktop and phone widths.

### Project Review Fixes (2026-12-28)

- **Private messages stay out of backups.** `./wf backup` packed `enquiries-to-read.md`, the triage report, into the archive. It now skips `enquiries*` files. `npm test` no longer reads that report, which made it fail.
- **Staging links keep their security headers.** `./wf stage` added a second `/*` rule to `_headers`, and Cloudflare keeps only the last rule for a path.
- **A preset is not called valid because a different one is broken.** `factory.candidate_errors` serves the MCP tools, the plan drafter and the evals.
- **`./wf eject` leaves out the owner's review record.**
- **Layout:** the picture beside the Home studio text is no longer padded with an empty strip, and the 404 page's links are spaced.
- **Release docs:** corrected the review, eject, restore, client deploy and smoke-check steps.
- **The form's error message names contact details only when the site has some.** It told visitors to use the listed details on sites that list no email or phone.
- **The spam check is ready for 258webco.com.** `hugo.toml` has the site key of its own Turnstile widget. It starts with the next deploy.
- **Plainer, truer wording on 258webco.com.** Home no longer makes an unsourced claim about other websites or says the sites are built by hand. The builder guide says we start from tested layouts. The cost guide lists the two prices separately. Each guide has its own opening line, and the Guides links say "Read:".
- **Visitors see "inquiry", not "enquiry".** This covers the pages, the form, its errors and the email subject. The stored keys, settings and commands keep the old spelling, so existing messages still load.
- **Small cleanups:** one approved claim that no page used is gone, and two guides no longer describe finished work as pending.

### Enquiry Triage (2026-12-26)

- **`./wf inbox triage` sorts the stored enquiries.** It writes `enquiries-to-read.md`: the messages a person should read, oldest first, and one line for each address it set aside. The rule is a count, with no AI: an address that wrote three or more times under three or more names is set aside. Someone who writes three times under one name is still read. `--from enquiries.csv` sorts an export without wrangler. On the December 25 export it kept 11 of 66 and set aside 55 from 5 addresses.
- **December 27.** Visitor text is shown as inline code with shortened previews. Triage validates export headings, preserves uncertain senders for review, rejects the source as output and replaces the owner-only report atomically. A valid empty export clears previous results.

### Review Fixes (2026-12-25)

Found by a review of the uncommitted Batch W and S work, then fixed with a test each.

- **`./wf stage --unstage` removes the right site.** A link named `stage-co` lost its `stage-` and the command went after `co`, then said "already gone". The name is now kept as typed. A name with no link here and none on Cloudflare is an error.
- **A Mac with no DNS no longer reads as "address free".** macOS answers "unknown name" for every address when DNS is down. Staging believes that answer only when the studio's own address resolves.
- **A damaged list is named.** A broken `reports/staging.json` or `reports/packages.json` gives one plain line, and `./wf package` stops before it writes a folder.
- **Menu addresses are checked before Hugo runs (`SITE_MENU_LINK_INVALID`).** `./wf status` and the agents' validate tool called a bad menu link valid, and the build then stopped. A path starting `/\` is refused too.
- **The contact facts check is steadier.** Opening times such as "8.00-17.00" are not read as a phone number. An extension in `data/site.yaml` is not a disagreement. Items titled "E-mail", "Email address", "Tel" or "Phone number" are checked and synced by `./wf facts` too.
- **Form labels are not sample copy.** A preset's `strings` no longer block a new copy as unchanged starter wording. The claims check still reads them.
- **An older construction copy needs its wording once.** `./wf upgrade` sends the new templates and `data/strings.json`, but never a client's preset. Copy the `strings` block from the factory's `data/presets/construction.json` into that copy's preset, or its project brief asks the general question. `data/strings.json` is reviewed content, so an approved copy shows a stale review after the upgrade.
- **A client copy never inherits the agent switch.** `WF_ALLOW` is taken out of a new copy's `.mcp.json`, and a test fails if it is committed here.
- **A stale Wrangler is not used.** The installed copy counts only at the version in `.wrangler-version`; otherwise the pinned one is fetched.
- **Test guards that could not fail now can.** The brand-layer guard reads class attributes only, so `partial "footer.html"` no longer counts as the `footer` class. The focus-ring check sees a clear, zero-width or see-through ring. A test ties the Turnstile action in the page script to the one the endpoint expects.
- **A `$` in a planner project name stays text.**
- **Docs tests pass (start of Batch D).** `CLAUDE.md` is `@AGENTS.md` again and `.gitnexusrc` stops GitNexus rewriting it. The October review's links are relative, two anchors in the hosting guide work, and no guide names a script that is gone.

Left as it was: `./wf upgrade` cannot tell a file the client deleted from one an older copy never had, so a copy made on 2026-12-24 may need `.wrangler-version` copied by hand. The staging and package lists are still written in one step.

### Security & Delivery (2026-12-25)

Batch S of `docs/project-review-2026-12-24.md`, items S1–S8, plus two faults found on the way.

- **A release blocker is gone.** Since `11f03f1` the thank-you page is hidden from search, but the output checker refused any hidden page except the 404. Every public build and every finished `./wf package` would have stopped. A test now builds an approved site for the public.
- **`./wf stage --unstage` works.** It ran inside the factory's own Pages project, where Wrangler refuses to delete a Worker. It now runs from an empty folder, and clears the entry when the Worker was already gone.
- **Staging cannot take over an address (S1).** `./wf stage` looks the address up first and refuses one that is in use, unless this same folder published it. `--replace` allows it, but never for another client's link.
- **AI tools are boxed in (S2).** The MCP tools run scripts only in this project, or in a copy that carries the factory's seal in the place it was made. `stage_site` and `draft_plan` are off until a person sets `WF_ALLOW`. An older, moved or restored copy needs `./wf upgrade FOLDER --write` once.
- **Packaged sites can be kept up (S3).** Each one pins its Wrangler version, records the factory commit, and keeps the form's own log messages with Cloudflare's per-visit records off. `./wf package --list` shows whose form code is older than the factory's. The steps are in the operator guide, "Send a fix to a packaged site".
- **Both lists are backed up (S4).** `./wf backup` includes `reports/staging.json` and `reports/packages.json`.
- **The workflows hold less (S5, S7).** No checkout keeps its token, and an unused write permission is gone. Hugo and Sass both come from `scripts/setup.py`, which checks each download's SHA-256. Wrangler comes from the lockfile, here and in `./wf stage` and `./wf inbox`. A test fails when any two pins disagree.
- **The https-only rule covers one address (S6).** `includeSubDomains` is gone from the pages and the contact endpoint, so an older http-only subdomain on a client's domain keeps working.
- **The spam check looks at where it was solved (S7).** A Turnstile token from another website or another form is refused.
- **No personal address in public files (S8).** A test keeps it out of the guides and `wrangler.toml`. Older commits still show it.

### Front End & Accessibility (2026-12-25)

Batch W of `docs/project-review-2026-12-24.md`, items W1–W14.

- **Client sites carry their own mark (W1).** `logo: "images/<file>"` in `data/site.yaml` becomes the header mark and the tab icon. Without one, the header shows the name and the tab shows its first letter on the accent color. The factory mark now belongs to 258 Web Co. only.
- **Focus rings are measured (W2).** `check_workshop.cjs` and `browser-checks.cjs` fail when a control's focus ring is missing or under 3:1, in light and dark mode. Axe does not check this.
- **Planner projects can be duplicated and deleted (W3).** Delete asks first and downloads a backup.
- **The planner keeps keyboard focus (W4)** when it redraws, and moves it somewhere sensible when a control is gone.
- **Search data on every page (W5).** `schema.html` adds breadcrumbs, questions, services and menus from the sections a page really has. Events are left out, because presets hold no machine-readable date.
- **Contact details cannot disagree (W6).** `./wf facts` also sets the Email, Phone and Hours items on the contact page. The build stops (`FACTS_DISAGREE`) when that page shows a different email or phone from `data/site.yaml`.
- **Fixed wording is data (W7).** `data/strings.json` holds it, and a preset's `strings` overrides it. The project brief asks about slope and utilities only in the construction preset. New defaults: "Compare the options", "Options compared", "Suited to".
- **Planner saving (W10).** Typing is one save when the keys pause, not one per key. The last words survive leaving the page. A full browser store no longer turns saving off for the session.
- **The contract matches the templates (W11).** `data/modules.json` lists optional fields too. A test renders all 117 layouts and fails when a template prints a field that is not listed, or never prints one that is. Clearing an optional label or notice in the planner no longer blocks the compile.
- **One-page menus (W12).** A one-page site starts with its anchored sections in the menu. A menu link with a missing anchor or an unsafe address stops the build, and `./wf launch-check` names links to pages the site does not have.
- **Brand layer guard (W13).** A test fails when a class the 258 Web Co. layer styles is no longer in a template.
- **Footer small print (W14)** is 12px, up from 10.4px, like the links beside it.

### Solo-Pro CLI, Harmony & Diff Hardening (2026-12-24)

Follow-up polish, CI/pin alignment, and Tier 1 solo-pro operator tools on top of Batches L, A1–A6, and F1–F17.

- **Review, intake, launch & watch CLI tools:** added `./wf review [--page SLUG]` (grouped `old -> new` text diffs since owner review), `./wf approve --by NAME [--page SLUG]` (stores reviewed text and allows per-page approval), `./wf questions [-o file.md]` (email-ready client questionnaire from open placeholders/facts), `./wf launch-check` (read-only pre-flight launch check), `./wf open --watch` (auto-rebuilds on source edits), `./wf stage --list` / `--unstage`, `./wf inbox ack`, and `./wf cost`.
- **Diff & edge-case hardening:** `enquiries.py delete` now clears matching `undelivered:` keys; `factory.py` tracks schema `leftover` errors per preset slug and handles `site.yaml` EOF without a trailing newline; `claims.py` `unsourced_numbers` no longer splits comma-grouped numbers like `$1,200` into `'1'` and `'200'`; `contact.js` trims whitespace-only `NOTIFICATION_WEBHOOK`; `stage.py` checks readiness before building and exits `0` on `--help`.
- **AI hygiene:** `draft_plan.py` reads `WF_DRAFT_MODEL` and `WF_DRAFTS_DIR`, wraps briefs in `<client_brief>` data tags, sets `timeout=180.0`, names `--max-tokens` on truncation, and logs usage to `reports/usage.jsonl`; `test_ai.py` writes drafts to a temp dir.
- **SEO, nav, a11y & MCP:** sanitized newlines in `og:image:alt` and added `BreadcrumbList` JSON-LD in `head.html`; `nav.html` supports `path#fragment` and `https://` links; `project-brief.js` falls back cleanly on focus; `mcp_server.py` fixed staging URL docs and `destructiveHint`.
- **CI, pins & docs harmony:** centralized `.wrangler-version` (`4.136.2`), added `sh scripts/check_package.sh` and scoped `permissions` to `.github/workflows/deploy.yml`, added `.dev.vars` and `.wrangler/` to `.gitignore`, created `docs/delivery.md`, reduced `CLAUDE.md` to `@AGENTS.md`, and aligned `README.md`, `roadmap.md`, `docs/operator-guide.md`, `docs/acceptance.md`, `docs/agency-workflow.md`, and `docs/cloudflare-setup.md`.

### Factory Correctness (2026-12-24)

Batch F of `docs/project-review-2026-12-24.md`, items F3–F17.

- **A refused release explains itself in codes (F3).** `build.py --json` now gives each reason its own code (`RELEASE_REVIEW_STALE`, `RELEASE_CLAIM_UNAPPROVED`, `RELEASE_SAMPLE_TEXT`, and others) instead of guessing one from the wording.
- **`site.yaml` edits fail out loud (F4).** A key that is missing or repeated, or a blank line inside a block, now stops with a plain message instead of doing nothing or leaving broken YAML.
- **A client copy has one README (F5).** Four guide files that all held the README text are gone.
- **Two sections of one kind keep separate anchors (F6).** A starter's anchor goes to the first one only, so a page with two FAQs compiles.
- **`./wf status` explains a broken site (F7).** It prints the validation errors instead of a traceback, and `--json` gives them with codes.
- **Broken JSON names its file (F8).**
- **A page called "Resources" survives the copy (F9).** Only the top-level `public` and `resources` folders are left out of a client copy.
- **Stale page stubs no longer block a release (F10).** The claims scan skips `_index.md` files, which a visitor never sees.
- **An ejected copy says how to turn Turnstile on later (F11).** Its Cloudflare guide lists the exact `_headers` lines to add.
- **A detail link without a closing slash keeps its page (F12).**
- **The compiler says what it changed (F13).** Added pages and sections, a second hero turned into a call to action, and an unknown layout are listed in the plan review, on the command line, and in the `compile_plan` tool result. Wording it adds is marked "To be confirmed".
- **Item links fall back to the home page when there is no contact page (F14).** "Mon - Fri: 9 to 5" keeps its whole title.
- **Safer upgrades (F15).** `./wf upgrade --write` refuses a client copy with uncommitted changes and a commit id that is not hex. A copy made from uncommitted factory work records that.
- **Small fixes (F16).** A tool of the wrong version is no longer cached under the pinned name. A project name cut at 54 characters cannot end in a hyphen. The build receipt reads `locale`. `./wf new --help` shows that command's own help.
- **Dead code removed (F17).** `scripts/verify_review.py` (use `npm run verify`), three unused partials, two unused functions in `handover.py`, and the `process` block in `data/site.yaml`.

### Honest Drafts (2026-12-24)

Batch A of `docs/project-review-2026-12-24.md` (A1–A6), plus F1 and F2.

- **A draft has real fields.** The plan a model returns now has a separate `intro`, `items`, and `notice` for each section, so one paragraph no longer shows twice (contact lines as intro and as items; an about paragraph as intro and body). Items can carry a price, a date, or a place where a section needs one.
- **Planning notes stay private.** Each page has a visitor-facing `description` and an optional `seo_title`. `purpose` and `goal` are no longer published as search text when a plan has those. A planner export without them works as before.
- **A draft can pick its look.** `tone`, `palette`, and `font_pairing` are in the plan, chosen from the factory's own lists.
- **Drafts are saved in the planner's own form.** `draft_plan.py` compiles the plan once, so every item is editable in the planner and a plan that cannot be built is refused at once.
- **One repair, never a loop.** A refused draft is sent back once with the exact reasons. That is a second paid call, and it is announced. A second refusal ends the run. The prompt now states the 8-item limit.
- **A wider claims net.** `claims.py` now flags opening hours ("24/7"), time promises ("same-day service", "within one business day"), free offers and fee promises, spelled-out counts ("twenty years"), phone numbers, and "family owned". A draft also lists every number its brief never stated.
- **Staging checks the words.** `./wf stage` refuses a site with unconfirmed claims unless `--draft` is given, and marks every page "Draft for review" until the owner has approved the content.
- **Every kind of preset error is reported (F1).** An empty name, a missing label, or an unknown key now fails `factory.py` and the build, as it already did in the MCP validator.
- **Sample wording cannot ship from `site.yaml` (F2).** A client copy drops the unused sample lines, and the release gate refuses "This client is fictional" in a copy's `site.yaml`.

### Lead Safety (2026-12-24)
From `docs/project-review-2026-12-24.md`, Batch L.
- **No silent enquiries:** the contact endpoint refuses messages unless an email or webhook notice is set. `STORE_ONLY = "true"` is the explicit way to store without one.
- **Missed notices are marked:** a stored enquiry whose notice failed leaves an `undelivered:` key with no personal data. `./wf inbox` reports the count, the oldest age, and any of these.
- **Spam costs less:** the rate limit runs after validation and the spam check, counts an IPv6 /64 as one visitor, and a failed store falls back to the notice.
- **Trap field renamed** from `website` to `leave-empty`, so browser autofill cannot fill it. The old name is still discarded.
- **Intake is checkable:** a GET to `/api/contact` answers with `x-intake: open` or `closed`. `scripts/smoke.py --form on` fails when the form is on and the endpoint is closed, and the release workflow runs it that way.
- **Releases come from `main` only**, and deploy with `--branch=main`.
- **Cache headers:** asset blocks in `static/_headers` drop the site-wide `Cache-Control` first, so fingerprinted files are cached for a year as intended. The build refuses a header set twice for one address.
- **Home title:** a home page titled just "Home", with no `seo_title`, is shown as the business name. `seo_title` is in the preset schema.
- **Exports are private:** `enquiries.py export -o` writes a file only its owner can read, and `./wf status` names any export left in the project folder.

### Ready Means Ready (2026-12-22)
- **Sample wording can no longer go public by accident:** a new copy records its starter text, `./wf status` lists every unchanged line, and a public build refuses it. `./wf approve --keep-sample-text` keeps neutral lines the owner has read; text that calls itself fictional is never kept. Placeholder links and any unfinished line in `data/site.yaml` now count as gaps too.
- **Claims scan:** catches number words, `percent`, star ratings, "since 1998", bonded and warranty wording, split statistics, and search titles. A "no" before a comma no longer hides the claim after it.
- **Staging per client:** links and Workers use the client's name, not the preset's, so two restaurants cannot overwrite each other.
- **Local business copies:** optional phone fact in the footer and search data, better search-engine business types, privacy pages in seven more starters, clinic, restaurant and nonprofit forms without a budget question, and no web-design FAQs in trade starters.
- **Public form needs a privacy page:** an indexable build with the form on refuses to finish without one.
- **Handover:** eject writes a real handover guide; the client deployment guide covers domain, form, email, launch and a test message.
- **Operator safety:** backups appear only once complete and always restore; one broken site no longer stops the care report; a broken plan file or a busy port gives a plain error; unreachable pages fail validation.
- **Planner:** undo no longer crosses into another project, and leaving with unsaved work warns you.
- **Phones:** menu and hours tables fit the screen, so prices are visible without scrolling sideways.
- **Sites a client can edit (`./wf package`):** turns a finished site into a folder for the client's own GitHub and Cloudflare accounts, with readable pages, the contact form, settings, an editing guide and a setup checklist. Covered by `scripts/test_package.py` and `scripts/check_package.sh`.
- **Local search details:** `./wf facts` asks for street address, town, postcode, opening hours and profile links, and the home page publishes only the ones given.
- Covered by `scripts/test_ready.py` and new cases in `scripts/check_workflow.cjs`.

### December 2026 Releases (2026-12-03 to 2026-12-21)
- **Newsprint editions (2026-12-03):** the 258 Web Co. brand layer, `newsprint` palette, day/night toggle and sun/moon hero, left out of client copies.
- **Studio content (2026-12-03):** the `/guides/` hub with six small-business guides, workbench imagery and paper textures.
- **Client staging (2026-12-03):** `./wf stage` and the `stage_site` tool publish a noindex, form-off copy for review.
- **Client upgrades and enquiry email (2026-12-03):** `./wf upgrade` sends committed factory fixes to a client copy; the contact function can email each enquiry through Cloudflare Email Sending.
- **Agent tools (2026-12-03):** the MCP server covers the full client-copy loop, and presets can set their own form wording.
- **Optional spam check (2026-12-21):** Cloudflare Turnstile support with a per-page security policy, off until its two settings exist.

### Milestone 14: Care Plans, Privacy Deletion, Guided Pages, and a Pinned Local Toolchain (2026-11-17)
- **Pinned Hugo installed privately:** `scripts/setup.py` now installs Hugo Extended 0.166.0 into `.tools/hugo` (SHA-256 checked; macOS `.pkg` unpacked with `pkgutil`, installer never run), alongside Dart Sass. `build.py` and `doctor.py` prefer the private tools, so a Homebrew upgrade (0.168.0 broke every local build) cannot break the pin. Setup skips tools already present and skips Hugo when PATH already has the pinned Extended build (CI). Covered by `scripts/test_setup.py`.
- **Doctor fixes:** the Hugo version check now accepts official release binaries, which print the commit (`v0.166.0-78400b4…+extended`). Pip advice detects an externally managed Python (Homebrew, PEP 668) and recommends a project `.venv` (now in `.gitignore`).
- **Care-plan check (`./wf care`, `scripts/care.py`):** runs every `smoke.py` check per site plus certificate expiry (WARN within 14 days), the http-to-https redirect, and response time (WARN over 2 s). Sites live in ignored `care-sites.txt` (one smoke command line each), kept by `./wf backup`. GET only; Markdown report under `reports/care/`. Covered by `scripts/test_care.py`. Review item E2.
- **Enquiry deletion (`enquiries.py delete --email`):** shows a person's stored enquiries and deletes them only after typing `delete` (or `--yes`), as the privacy page promises. Review item H8.
- **Guided page choice:** `./wf new` asks which pages to keep, in menu order; a set that breaks a required page or link is explained and asked again.
- **Production-like preview:** `build.py --serve` (`./wf open`) sends the built `_headers` site-wide block (CSP included) and serves the site's own 404 page.
- **Small:** `./wf -h` describes every command; Dart Sass extraction uses `filter='data'`.
- **Functions only where needed (review M19):** `static/_routes.json` runs Pages Functions for `/api/*` and top-level dotfiles only, so pages and assets cost no Functions quota. `scripts/test_smoke.py` pins the rule set (including that every `functions/` file is routed), and the preview workflow now smoke-checks each upload at its own deployment URL.
- **Planner split into modules:** the 37 KB single-closure `assets/js/workflow.js` is now `assets/js/workflow/` (`data`, `model`, `state`, `views`, `main`), bundled by Hugo's built-in `js.Build` into the same `js/workflow.<hash>.js`. Same HTML and behavior; all workflow, fidelity, workshop and component browser checks pass; 11.5 KB gzip of the 15 KB budget.
- **Development dependencies in `.venv`:** documented in `CLAUDE.md` and the README; test copies skip it.
- **`./wf` and the MCP server use `.venv` on their own** when it exists, so the MCP `draft_plan` tool finds the SDK; `scripts/test_mcp.py` now starts the configured command and checks the handshake.
- **Actions pinned to commits (review M9):** every workflow `uses:` is an exact commit with its release tag as a comment (checkout v7.0.1, setup-node v7.1.0, setup-python v7.1.0, wrangler-action v3.15.0, actions-hugo v3.3.0); `scripts/test_smoke.py` fails on a movable tag.
- **Long business names (review H4):** an optional `short_name` in `data/site.yaml` is used in page titles only; the header, footer and search data keep the full name. `new_site.py` refuses a copy whose titles would reach 60 characters with a clear fix (`--short-name`, or a guided question asked only when needed).
- **Shared tool cache:** `setup.py` keeps each pinned tool in `~/.cache/website-factory` (hard links, no extra disk), so setup in a new client copy takes seconds and needs no download.
- **Fonts in client copies (review M5):** a preset without a font pairing now gets `modern` explicitly, so the copy keeps one font family instead of five.
- **Every family in a starter (roadmap, decided 2026-11-18: add where they fit):** the 13 families no preset used now appear where they fit: booking and access (clinic), glossary (consultant), eligibility and announcements (nonprofit), updates (local-service), delivery (restaurant), specifications and downloads (construction), inclusions (contractor), and bento, logos and testimonials (agency). Their copy is guidance plus "to be confirmed" placeholders; no invented quotes, partners, prices or figures. The agency starter's unused invented sample quotes were replaced by a placeholder. Only the agency starter gains a claim to confirm (the testimonial), alongside its existing sample prices.
- **Readable validators (review M15):** `scripts/factory.py` and `scripts/check_site.py` reformatted with `ruff format` (same syntax tree, existing quotes kept; settings in `ruff.toml`), one statement per line instead of many.
- **One license naming rule:** Inter's license is now `static/fonts/OFL-inter.txt` like every other font, so validation and font pruning lose their special case (review Low).
- **Enquiry summary (review E3):** `enquiries.py summary` counts stored enquiries by month and project type with no names or addresses, for a care-plan report.
- **Client CI (review E1, M17):** every new client copy gets `.github/workflows/check.yml`, which installs the pinned tools, builds, and runs the client checks on each push. It deploys nothing and uses the master's exact action commits. `./wf backup` now includes `.github/`.
- **Restaurant menu at `/menu/` (review M20)**, **`compile_plan` renames the preset as well as the slug (review M14)**, and **a docs map (`docs/index.md`, review M18)**.

### Milestone 13: Component Library Expansion & Three Layouts per Family (2026-10-14)
- **Eight New Section Families:** Added 8 new practical section families addressing distinct visitor needs: `announcements` (cards, rows, spotlight), `booking` (steps, cards, rows), `delivery` (cards, definitions, table), `access` (cards, definitions, disclosures), `eligibility` (cards, checklist, disclosures), `downloads` (cards, rows, table), `specifications` (definitions, table, cards), and `updates` (timeline, cards, rows).
- **Uniform Three Layouts per Family:** Expanded all 31 existing families to three variants each, bringing the library to 39 families and 117 variants across the system.
- **Catalog Layout Comparison:** Added native radio toggle at `/site-kit/catalog/` offering `Full width` and `Compare layouts` (side-by-side comparison on desktop viewports >= 1200px, responsive column stacking on smaller screens) operable without JavaScript and keyboard-accessible.
- **Project Brief Enhancements:** Multiple independent project brief instances supported with unique instance IDs and isolated step validation.
- **Structured Contracts & Schema Hardening:** Updated `schemas/preset.schema.json` and `schemas/plan.schema.json` with strict type validation and required structured item fields for delivery, specifications, downloads, and updates.
- **Automated Verification:** Verified via `scripts/check_components.cjs` (Playwright WCAG A/AA across light/dark themes, 320/900/1440 widths, layout comparisons, unique IDs, planner choices), `scripts/test_three_layouts.py` (compilation and content preservation for all 117 variants), and `scripts/test_component_expansion.py` (item field contract enforcement for the 8 new families).
- **Follow-up (2026-10-14):** `test_three_layouts.py` and `test_component_expansion.py` now run in `npm test`. Indexable builds refuse an inquiry site whose contact form is off.

### Milestone 12: Review Remediation & Creator Workflow Improvements (2026-10-03)
- **Review Corrections Implemented & Verified:** All sixteen findings (F01–F16) from the October 3 review addressed and verified clean through `scripts/verify_review.py` (run `20261003T231543844201Z`, 21/21 gates passed).
- **Unified Operator CLI (`wf`):** Created root command runner (`scripts/wf.py`, executable `./wf`) providing unified entry points for `new`, `status`, `open`, `check`, `approve`, `handover`, and `backup`.
- **Creator Starter Compositions:** Added 3 creator starters (`creator-portfolio`, `creator-writer`, `creator-audio`) with `site_type: "creator"` and flexible `contact_mode` options (`inquiry`, `email`, `link`, `off`), supporting credential-free HTTPS action/resource links without forcing business services or inquiry forms.
- **Shared Scaffold Core:** Consolidated source-copy logic into `scripts/scaffold_core.py` with contract-versioned origin receipts (`scaffold-origin.json`) and atomic directory scaffolding for factory and vertical sites (`scripts/vertical_site.py`).
- **Release Gating & Content Review:** Explicit owner content review recording (`./wf approve` writing `data/content-review.json` with field/asset digests), build freshness binding (`.factory-receipt.json`), release ID verification (`factory-release.json`), and strict claims/placeholder gating for indexable releases.
- **Concurrency & Output Protection:** Implemented canonical sibling destination locking (`scripts/output_lock.py`) preventing output corruption or race conditions.
- **MCP Server Hardening:** Added JSON-RPC envelope validation, malformed type early rejection, preserving granular factory diagnostics with JSON path pointers and repair hints.
- **Functions Security Headers:** Enforced explicit security headers (`X-Content-Type-Options`, `Content-Security-Policy`, etc.) across all Cloudflare Pages Function response paths (JSON, HTML redirects, method rejections).
- **Planner Workspace UX:** Focused single-section accordion editing, layout variant switching, direct item field editing, typing-burst undo/redo grouping, and browser file-picker project saving with a 15 KB workshop gzip budget.

### Milestone 11: Planner Fidelity, Starter Round-Trip & Single-Pass Scaffolding (2026-09-29)
- **Planner Starter Fidelity:** `assets/js/workflow.js` exports versioned section content blocks (`contentVersion: 1`), keeping every renderer field, stable page keys, anchors, tones, palettes, and font pairings. Dedicated input controls allow editing individual item fields, image alts, and secondary actions directly, preventing paragraph-level AI copy proposals from overwriting item structures. Starter profiles in `layouts/_default/kit.html` are serialized via `readFile` strings to prevent Hugo map serialization from sorting keys and altering authored navigation order.
- **Plan Compiler Hardening (`scripts/from_plan.py`):** Schema-validates nested structured items and content blocks, resolves bare `#anchor` targets to section owning pages, strictly rejects multi-project export files, and safely restores starter item structures on exact prose matches without overwriting edited text.
- **Single-Pass Client Creation (`scripts/new_site.py`, `scripts/factory_run.py`):** `new_site.create()` accepts an in-memory `profile` kwarg, applying the compiled preset profile once prior to asset and page pruning. This eliminates the base-preset sculpting indirection (`BASE = 'consultant'`) and guarantees client copies retain their planned resources directly.
- **Gate & Runner Reliability:** Minified `data-enabled=true` form flags supported in `scripts/check_site.py`. CI workflows (`deploy.yml`, `preview.yml`) pinned to `ubuntu-24.04`. GitNexus code intelligence index and rules integrated into `AGENTS.md` and `CLAUDE.md`.
- **Fidelity Testing Harness:** `scripts/check_planner_fidelity.cjs` (Playwright browser test covering all starters, exports, reload, import, editing, undo, responsive layout, and scoped axe WCAG checks) and `scripts/test_plan_fidelity.py` (semantic fidelity, starter field preservation, legacy edit protection, and client copy verification).

### Milestone 10: Review Hardening & Schema Alignment (2026-09-26)
- **Streamed request payload cap:** `functions/api/contact.js` enforces a 64 KB limit counting received stream bytes with web-standard `Blob` parsing into `FormData`.
- **Schema-driven plan compiler validation:** `scripts/from_plan.py` uses `schemas.plan_schema` and `schemas.validate` directly, providing standardized JSON path diagnostics (`$.path`) while keeping relaxed acceptance for planner backup imports.
- **Site output audit:** `scripts/check_site.py` checks stylesheets for cross-origin assets with single-pass canonical URL parsing.
- **Build and runner failure handling:** temp file cleanup isolated to process-owned files (`scripts/build.py`) and rollback of partial copies on failure (`scripts/factory_run.py`).
- **Button destination enforcement:** `action_url` ensures only valid internal paths, anchors, or `mailto:`/`tel:` destinations are accepted, with bare `#anchor` targets scoped to the section's owning page.

### Milestone 9: Links, Fonts, and Guided Setup (2026-09-23)
- Section `anchor` ids with validated deep links; validated `mailto:`/`tel:` links rendered as clickable item text; output checks for invalid and Hugo-sanitized (`#ZgotmplZ`) links.
- Optional heading font, `data/fonts.json` pairings (Source Serif 4, Fraunces, Nunito, Atkinson Hyperlegible Next, Inter; all OFL-1.1), `--fonts`, font validation, and a 90 KB preload budget.
- `scripts/new_site.py --guided`: one question at a time with lettered choices for preset, palette, and fonts.
- Link and resource validation (Phase 4): section anchors, validated `/page/#anchor` deep links, and validated clickable `mailto:` and `tel:` links, with output checks for bad or unsafe links.

### Milestone 8: AI-Ready Production Tooling (2026-09-23)
- JSON Schemas for presets and AI plans, generated from the module registry; `--json` results with stable error codes.
- Claims check (`scripts/claims.py`) with owner approvals; release builds fail on "To be confirmed" placeholders.
- Claude-drafted page plans from a brief (`scripts/draft_plan.py`), one command from brief to checked client copy (`scripts/factory_run.py`), and an eval harness with test briefs (`scripts/eval_plans.py`).
- MCP server exposing the factory to agents (`scripts/mcp_server.py`, `.mcp.json`).
- Handover report generator, local visual regression check, and manual Cloudflare preview deploys.
- Clinic, restaurant, and non-profit presets; five contrast-checked palettes; outside form services via `formAction`; `llms.txt`.
- Phase 5 (form providers): any `https://` form service through `params.formAction`, with the built CSP extended for that origin only.
- Phase 6 (archetypes and design presets): clinic, restaurant, and non-profit presets; five contrast-checked palettes.
- Phase 7 (handover): `scripts/handover.py` writes the acceptance report for a client copy.

### Milestone 7: Launch Readiness Corrections (2026-09-23)
- Production deploy switches the contact form and `ENQUIRY_ENABLED` on together through one **Accept enquiries** workflow input, and fails if they disagree.
- Added a privacy notice page to the `258webco` preset, linked from the footer and the enabled form.
- Removed the fictional Work page and case-study claims from the `258webco` preset.
- Removed the unusable Pages email path from `functions/api/contact.js`, the unused `IMAGES_BUCKET` binding, and the duplicate pull request workflow; aligned the Pages project name and added CI and browser-launch timeouts.
- See `docs/project-review.md` for the full review and remaining proposals.

### Milestone 6: Plan-to-Preset Compilation, Cloudflare Hardening, & Quality Gates
- Built planner-to-preset compilation engine (`scripts/from_plan.py` & `scripts/test_from_plan.py`) converting low-fidelity planning workspace JSON exports into validated factory presets (`data/presets/<slug>.json`), with in-memory validation protecting existing files on colliding slugs.
- Introduced `258webco` production business preset and configured as active studio preset (`data/factory.json`).
- Hardened Cloudflare Pages contact function with IP-based rate limiting (best-effort 5 req / 10 min), 90-day retention TTL (`expirationTtl`), and HTTP response checking (`res.ok`) on `NOTIFICATION_WEBHOOK` calls.
- Implemented `NOTIFICATION_WEBHOOK` support for real-time enquiry alerting and documented true KV storage-first architecture in `HAPPY-PATH.md`.
- Secured internal build inventories and dotfiles via Cloudflare Pages middleware (`functions/_middleware.js`) and cache/index headers (`static/_headers`).
- Extended output reconciliation in `scripts/build.py` to prevent untracked `.js`, `.css`, and `.map` files from lingering in production builds.
- Optimized self-hosted variable Inter font to 20.5 KB.
- Integrated automated verification quality gates and local Pages integration tests (`sh scripts/check_contact.sh`) into `.github/workflows/deploy.yml`, gating production releases on explicit owner confirmation (`workflow_dispatch`).

### Milestone 5: Cloudflare Pages Deployment & Contact Function Integration
- Migrated default hosting & form delivery from Netlify Forms to Cloudflare Pages Functions (`functions/api/contact.js`).
- Implemented durable delivery path: durable KV storage (`ENQUIRY`), with honeypot spam protection, length checks, and progressive-enhancement no-JS HTML redirect (`303 See Other`).
- Enforced explicit intake authorization (`ENQUIRY_ENABLED = "true"`) and storage-first receipt guarantee (returns 502 on storage failure without acknowledging receipt).
- Hardened client scaffolding in `scripts/new_site.py` to write unconfigured deployment files, preventing client copies from inheriting live bucket names, KV IDs, or active intake variables.
- Built local test harness (`scripts/check_contact.sh` and `scripts/test_contact_endpoint.mjs`) validating accepted, stored, redirected, rejected, unopened-intake, and failure paths.
- Hardened output reconciliation in `scripts/build.py` with parent directory conflict preflight and crash-resilient manifest recording.
- Enforced 2 MB backup capacity limits in `assets/js/workflow.js` and `scripts/check_workflow.cjs`.
- Made `noindex` a configurable release parameter in `hugo.toml` and `scripts/check_site.py` (`HUGO_PARAMS_NOINDEX`).
- Created step-by-step account onboarding and deployment runbook in `docs/cloudflare-setup.md`.

### Milestone 4: Living Style Guide & Kitchen-Sink Expansion
- Expanded component collection to 20 module families / 41 variants with additions of `features` (grid, split), `logos` (grid, inline), `timeline` (vertical, cards), and `bento` (mosaic, compact).
- Dedicated interactive Living Style Guide at `/site-kit/style-guide/` covering color swatches (light/dark semantics and archetype tone accents), fluid typography specimens, 8-step spacing visualizer, buttons, badges, card primitives, form controls, tables, and native disclosures.
- Automated Playwright/axe WCAG A/AA validation covering all 41 variants and the style guide page across 320px–1200px viewports with zero horizontal overflow.

### Milestone 3: The Website Factory (Kitchen-Sink Master & Workshop)
- Composition-driven rendering engine (`layouts/partials/factory/`) executing declared ordered sections.
- 16 module families with 33 rendered variants documented in `data/modules.json` and demonstrated in `data/examples.json`.
- Visual workshop at `/site-kit/` including variant catalog and live preset previews.
- 4 business archetype presets (`agency`, `contractor`, `consultant`, `local-service`).
- Selective page copying and asset tree pruning in `scripts/new_site.py` and `scripts/build.py`.
- Manifest-tracked build output reconciliation protecting untracked and owner-modified files.

### Milestone 2: Reusable Client Starter
- Centralized site brand, navigation, and theme configuration in `data/site.yaml`.
- Initial client scaffolding script (`scripts/new_site.py`) with exclusive directory creation and placeholder domain defaults (`example.invalid`).
- Base-path and subpath link/asset resolution.
- Focused regression tests validating isolated builds, brand replacement, and broken-link detection.

### Milestone 1: Reference Marketing Site Baseline
- Complete 5-page agency marketing site plus 4 case study detail pages and contact receipt page.
- Responsive Sass architecture, dark/light theme tokens, self-hosted Inter variable font.
- Responsive WebP/JPEG image processing, HTML/CSS hero illustration without extra image requests.
- Automated axe checks reported no detected WCAG A/AA violations in the tested mobile and desktop views. This is scoped evidence, not accessibility conformance certification.
