# Factory operator guide

The factory turns a selected preset or saved page plan into an independent Hugo
site. Use the short launcher to create, resume, check and recover local work.

## Start and resume

Python 3.11+, the pinned Hugo Extended and Dart Sass are required. Optional test
tools are installed through the existing requirements and package lockfiles.

```sh
./wf new
./wf facts
./wf status
./wf review
./wf questions
./wf open          # add --watch to rebuild automatically on edits
./wf launch-check
```

`new` reuses the guided, lettered setup. It creates a separate destination that
must not exist. Use `./wf new ../my-site --name "My Site" --preset creator-writer`
when the choices are already known. In the client copy, `facts` walks through the
confirmed business details in `data/site.yaml` (tagline, description, address,
email, phone, hours, location, footer notice, and social-card caption) one question at a
time, validating syntax and saving atomically. It also sets the Email, Phone and Hours items on
the contact page, and the build stops if that page shows a different email or phone. `review` groups changed fields by page
with `old -> new` text since owner review (pass `--page SLUG` to narrow it); `approve --by NAME`
also accepts `--page SLUG` for incremental sign-off. `questions` turns open placeholders,
claims, and missing facts into an email-ready Markdown questionnaire for the client.
`launch-check` runs a read-only pre-flight check before going live. `open` builds and serves
the current source on localhost (`--watch` rebuilds automatically on edits). In the master,
use `./wf open --workshop` for the planner, `./wf stage --list` / `--unstage NAME` to manage
staging links, `./wf package --list` to see which handed-over sites need a form fix, `./wf inbox ack` to clear handled undelivered-notice alerts, and `./wf cost`
to summarize recorded AI draft token usage. See [docs/delivery.md](delivery.md) to choose
between staging, Cloudflare Pages, `./wf package`, and `./wf eject`. These commands perform
local work unless noted (`stage`, `care`, `inbox`). Nothing publishes a live site or enables intake.

For a persistent shell shortcut, an optional alias is:

```sh
alias wf='./wf'
```

This works from a factory or client project directory. No shell profile has been
changed automatically.

## Edit the appropriate source

| Subject | Authority |
| --- | --- |
| Composition, page title and description, copy and section order | Selected JSON in `data/presets/` |
| Brand, logo, shared contact details, menu, fonts and colors | `data/site.yaml` |
| Fixed wording the templates add (table headings, link labels) | `strings` in the preset; defaults in `data/strings.json` |
| Detail pages and their metadata | Retained Markdown in `content/` |
| Form budget choices and wording | `data/contact.yaml` |
| Indexing, language and form rendering | `hugo.toml`, with supported explicit build overrides |
| Per-deployment intake | Owner-controlled `wrangler.toml` and hosting configuration |

A menu link is a page (`/services/`), a section (`/services/#questions`) or a full `https://`
address. A link to a page the preset leaves out is left out of the menu too, and
`./wf launch-check` names it. A one-page site starts with its anchored
sections in the menu.

The planner carries structured section content into its export. Its default view
expands one section; “Show all section fields” restores the longer editor. Layout
selectors and item controls edit the same content contract used by the compiler.
Copy changes return the affected section to draft. Redo is available after undo.

The project list can open, duplicate or delete a project. Delete asks first and downloads a
backup. Typing is saved when the keys pause and when you leave the page. If the browser's
storage is full, your edits stay on screen: export a backup, delete a project, and saving
starts again with the next edit.

“Save project file” uses the browser's file picker where supported and otherwise
downloads a portable backup. Browser storage remains tied to its origin. A file
handle is remembered for this session only; later sessions use import or the picker.
This is explicit saving, not automatic cloud synchronization.

Three creator starters cover a portfolio, writing and audio project. They use
`site_type: "creator"` and `contact_mode: "off"`, require only a home page and do
not acquire services or an inquiry form during compilation. `email` and `link`
modes omit the built-in inquiry form too; put the chosen destination in section
actions. Credential-free HTTPS links are supported for buttons and resource items.
Unknown creator facts remain “To be confirmed.”

## Review changed content and make a release artifact

```sh
./wf check
./wf status
./wf handover
```

`check` builds, checks generated output and runs strict whole-site claims and
contrast checks. It is not the full regression suite. Draft previews can build
with open content questions; strict checks tell you what remains.

A new copy starts with sample wording. `./wf status` lists every sample line you have not changed, and
a public build stops while any remain. If some neutral lines suit the client as they are, read them,
then run `./wf approve --keep-sample-text`. Lines that call themselves fictional or sample can never be
kept this way. `approve` needs a current build, so you approve what you actually looked at.

`status` prints a short plain-text summary (pass `--json` for the full JSON
payload) comparing current sources with the last build receipt and listing open
claims, unresolved placeholders, and fields that differ from the most recent
owner content review. Scaffold sample values in `data/site.yaml` (`awaiting
confirmation`, `awaiting review`, and `example.invalid` email lines) count as
blocking placeholders until replaced (for example with `./wf facts`). Unchanged
field evidence is retained. Pattern-based claims checking covers only recognized
categories; zero matches does not establish that every assertion is true.

### Final delivery without the factory

When the client takes the code and may not be in touch again, hand over an ejected copy.
Run it inside the client's copy: eject takes the folder it is run in, so from the factory it would hand over the 258 Web Co. site.

```sh
cd ../client
./wf eject ../client-delivery        # --draft allows open claims; for previews only
```

It writes a new folder that needs only Hugo Extended and Dart Sass (`hugo --minify`). The registry,
schemas, scripts, planner, `wf`, MCP and agent files are left out; the README and
`docs/cloudflare-setup.md` are rewritten for plain Hugo, and the build's finished `_headers`
(including any form-service or Turnstile CSP rules) is copied into `static/_headers`. Before keeping it, eject builds the copy with
plain Hugo and compares every generated file with this project's build. Any difference deletes the copy.
Copy still lives in `data/presets/<name>.json`; `layouts/partials/factory/module.html` still draws it.
The unused workshop branches in `head.html`, `compose.html`, `nav.html` and `footer.html` stay, inert.

After ejecting, the new folder is the source of truth: edits here never reach it, and it cannot be
regenerated from plans. For a care-plan client, keep working here and eject again each time instead.

### A site the client edits themselves

When the client wants to change their own pages, package the finished site for their Cloudflare account:

```sh
./wf package ../client ../client-website --domain example.com   # --draft to look at unfinished content
```

The new folder has:

- `site/`: the finished pages as readable HTML, with one file per photo.
- `worker.js`, `contact.js`, `wrangler.toml`: the contact form and Cloudflare settings. The form refuses
  every message until the setup steps switch it on.
- `README.md`: a one-page editing guide for the client. GitHub shows it when they open the repository.
- `SETUP.md`: your checklist for accounts, domain, email, form, launch and local search.

It passes the same content checks as eject, and also needs a current content review and a privacy page
if there is a form. Nothing is uploaded.

- **It is one-way.** Once the client edits a page, packaging again would lose their edits.
- **Menus and footers repeat on every page.** The client changes them with find and replace.
- For a client who never edits, keep working here and use Pages or eject instead.

`sh scripts/check_package.sh` runs a sample package on Cloudflare's local runtime and tests the form.

After actually reviewing the changed facts, destinations and retained asset rights,
the owner can record that decision:

```sh
./wf approve --by Ryan
```

This is an explicit content decision, not an automated approval. It records the
reviewer, time and current field/asset hashes in `data/content-review.json`. It
refuses open detected claims and placeholders. Confirm exact claim wording in
`approved_claims` only when supported by the owner; retain the source evidence
with the project. An edit invalidates the changed fields. New client copies drop
the review and all inherited claim approvals.

An indexable build requires current content review, no open detected claims and no
unresolved placeholders. It also requires a real domain and a valid visitor path
for inquiry mode (an indexable release with the form off is refused in inquiry mode,
because visitors would see a disabled form and no contact path). The internal
workshop cannot become an indexable release. When the built-in form is rendered on,
the deployment file must also enable intake; an external form destination uses its
separate owner-configured path. Set the `RATE_LIMIT_SALT` secret (`npx wrangler pages secret put RATE_LIMIT_SALT --project-name <slug>`) to prevent reversal of stored IP hashes. Optional Cloudflare Turnstile spam protection (`TURNSTILE_SECRET` secret + `turnstileSiteKey` in `hugo.toml`, `docs/cloudflare-setup.md` step 5c) stays off until both keys are set. Release authorization remains separate from content review. See `docs/brand/README.md` for studio positioning, sales proposals, agreements, and client delivery templates.

`.factory-receipt.json` binds source hashes, settings, tool pins and output hashes.
`factory-release.json` exposes only a version and opaque release ID. Cloudflare
middleware hides the private dotfiles. Handover fails readiness when source or
recorded output has changed. A missing old receipt is fixed by rebuilding.

After an explicitly authorized deployment from your own machine, a read-only identity check is:

```sh
python3 scripts/smoke.py https://your-domain.example --expected-release-file public/factory-release.json
```

The GitHub workflow makes this check itself, against its own build. Your local `public/` has different
settings, so it never matches a workflow release.

## Care-plan check

For each live client on a care plan, add one line to `care-sites.txt` in the
project folder, written like the smoke check's options:

```text
https://258webco.com --form on
https://client.example --no-endpoint   # uses an outside form service
```

Then run it weekly:

```sh
./wf care
```

Check your own enquiries at the same time: `./wf inbox` says how many are stored, how old the
oldest is, and whether any arrived with no notice sent.

`./wf care` runs every smoke check, plus certificate expiry (WARN within 14 days), the
http-to-https redirect, and home page response time (WARN over 2 seconds). It
sends GET requests only and never submits a form. The report is plain Markdown
saved under `reports/care/`, ready to send to the client. `care-sites.txt` stays
out of Git and is included in `./wf backup`. Exit status 1 means a check FAILed.

The check sends GET requests. It does not demonstrate form intake or send an
enquiry. The production workflow now compares the uploaded release ID after its
owner-authorized publish step. It still requires the owner-controlled workflow
dispatch; no deployment occurred during remediation.

## Stage a client copy for review

During development the client reviews their site at `https://<client-name>.258webco.com/`.
The name comes from the copy's `wrangler.toml`, so two clients on the same preset get two links.
From the factory:

```sh
./wf stage ../client             # prints the link to send the client
./wf stage ../client --draft     # the same, although claims are still unconfirmed
./wf stage --list                # every link, and the folder behind it
./wf stage --unstage client      # remove one: the name in the link, or the copy's folder
```

**An address that is already in use is refused.** Cloudflare's tool replaces whatever is on an address
without asking, so the factory looks first. It goes ahead when nothing answers there, or when
`reports/staging.json` says this same folder published it.

- If what is there can go, add `--replace`. It never takes a link from another client's folder.
- After `--unstage`, an address can take a few minutes to clear.
- No network or no DNS means no answer, so staging stops rather than guess.
- `--unstage` wants the name in the link. A name with no link here and none on Cloudflare is an error, not a success.

A staging link is public, so the words are checked first. Until the owner approves the content
(`./wf approve`), every staged page carries the line "Draft for review. This content is not approved
for publishing." A site with unconfirmed claims (`./wf status`) is refused unless you add `--draft`.

Run it again after each change; the link stays the same. The `stage_site` tool for agents is off
until you switch it on (**What agents may run**, below).

Each copy becomes a static-only Cloudflare Worker named `stage-<client-name>` in the 258webco account,
and wrangler creates the subdomain's DNS record and certificate. Staging is never a release: it is always noindex (page tag and `X-Robots-Tag`),
the contact form is off, no Functions or KV are deployed, and dotfiles are not uploaded. Anyone
with the link can open it. It needs `npx wrangler login` once. A client named `www`, `mail`,
`email`, `forms`, `api`, `staging` or `preview` is refused, because those subdomains are taken.

### Hand the site to the client

The client owns the finished site in their own Cloudflare account:

1. The client creates a free Cloudflare account and adds their domain there, either moving the
   DNS to Cloudflare or transferring the registration (`docs/migrating-domains-from-godaddy-to-cloudflare.md`).
2. They invite you to that account, or you hand the copy over (`./wf handover`, `./wf eject`).
   If they will edit pages themselves, use `./wf package` and follow its `SETUP.md` instead of step 3.
3. Set up hosting in their account (`docs/cloudflare-setup.md`), with the owner's approval for
   the release and for turning on the contact form.
4. Remove staging from the factory: `./wf stage --unstage <client-name>`. Its DNS record goes with it.

## Upgrade a client copy

Factory fixes reach a client only when you send them. Commit the factory change, commit the
client copy, then from the factory:

```sh
./wf upgrade ../client           # dry run: what would change
./wf upgrade ../client --write   # apply it
```

It sends only factory-owned code (layouts, styles, scripts, functions, schemas, module and
tone contracts) and only what is committed. Content, presets, `data/site.yaml`, images,
`hugo.toml`, `package.json` and `wrangler.toml` are never touched. A file the client copy
changed is left alone and listed under **Hand-merge**, with the `git diff` command that shows
the factory's change; it stays listed on later runs until it matches the factory. Then, in
the copy: `./wf check`, review `git diff`, deploy as usual.

`--write` refuses a client copy with uncommitted changes, so commit the copy first. Then the
upgrade is one diff you can review and undo. `package.json`, `.gitignore` and the copy's
workflow file are written for each copy and are not compared; check those by hand.

Copies made before 2026-12-03 do not record their factory commit. Pass it once with
`--from COMMIT` (the factory commit from around the day the copy was made).

## Send a fix to a packaged site

A site made with `./wf package` has left the factory, so `./wf upgrade` cannot reach it. Its pages
belong to the client. One file is still factory code: `contact.js`, which receives the contact form.

```sh
./wf package --list    # each domain, its folder, and whether its form code is current
```

The list lives in `reports/packages.json`. Drafts are not on it. When a site is marked **OLDER**, work in
its packaged folder:

1. Pull the client's latest changes first.
2. Copy `functions/api/contact.js` from the factory over `contact.js`. Change nothing else.
3. Read the changelog. If the form now keeps or sends something different, update their privacy page.
4. Commit and push. Cloudflare publishes it from the repository.
5. Send one real test enquiry. Then `./wf package --list` says "current".

`package.json` in that folder pins the Wrangler version the factory tested, and its `made_from` says which
factory commit the package came from.

## What agents may run

Agents drive the factory through its MCP server (`scripts/mcp_server.py`, set up in `.mcp.json`).

- **Staging and paid drafting are off.** `stage_site` publishes in public and `draft_plan` spends money.
  The simple way is to run the command yourself. To let an agent do it, add
  `"env": {"WF_ALLOW": "stage"}` to the server's entry in `.mcp.json` and restart the agent. Use
  `"draft"` for drafting, or `"stage draft"` for both. Take it out afterwards, and do not commit it
  (a test fails if it is there). A new client copy never carries the switch.
  An agent with a terminal could still run `./wf stage` itself. `AGENTS.md` tells it to wait for your word.
- **Only copies this factory made.** The tools run scripts inside the folder they are given, so they
  accept this project or a copy that carries the factory's seal, in the place where it was made.
  Any other folder is refused before anything in it runs.
- **An older, moved or restored copy needs its seal once:** `./wf upgrade ../client --write`.

## Backup and recover

```sh
./wf backup
./wf restore reports/backups/ARCHIVE.zip ../recovered-site
./wf preview-plan saved-project.json ../draft-preview
```

Backups contain source, docs, schemas and supporting project metadata, excluding
Git history, local environments, generated sites and visitors' messages (`enquiries*` files).
The lists of staging links and packaged sites are included. Restore validates paths and
requires a new destination.

A restored folder has no Git history, and `./wf upgrade` needs it. To get a working factory back:

1. Clone the repository and run `python3 scripts/setup.py` in the clone.
2. Restore the archive beside it. Copy over anything newer than the clone, plus `care-sites.txt`,
   `reports/staging.json` and `reports/packages.json`.
3. The key behind the copies' seals is not backed up. In the clone, run `./wf upgrade ../client --write`
   once for each copy agents work in.

Keep copies off the machine when that level of recovery
is needed. Previewing a saved plan creates a checked client and serves it; it does
not make another API request. Direct preview from the browser editor remains a
future local-bridge feature.

Paid drafting checks the destination and required build executables first. Original
model text is retained under ignored `reports/drafts/` before conversion. The brief
workflow also reserves a neighboring `.draft.json` recovery file. Oversized content
is rejected instead of silently shortened. A failed provider call may leave an
empty reserved recovery file; inspect it before explicitly removing it or choosing
another destination. A draft that cannot be built is sent back once for repair, which is a second paid
call. It never repeats after that.

## Specialist verticals

The contractor and restaurant adapters require their sibling source checkouts.
The contractor uses the same interpreter as the launcher and requires the pinned
PyYAML in `requirements-vertical.txt`. The launcher validates dependencies and
options before copying, completes the adapter in a temporary directory, checks
the scaffold receipt contract and only then reserves the final destination.
Failure removes only the temporary or exclusively created destination.

Generic client copies include their own README, agent instructions, capability
manifest, schemas and `wf` launcher. Their docs describe the retained preset and
do not offer a missing master workshop or specialist launcher.

## Verification and evidence

```sh
npm run verify
```

This runs the fast gates on a clean copy of the project, the way CI sees it. It makes
no live model request and does not deploy. The browser checks and the Pages contact
test (`sh scripts/check_contact.sh`) are separate; see `AGENTS.md`, **Checks before pushing**.

Accessibility evidence is scoped to the checks and journeys actually exercised.
Use bounded checks for changed interactions and retain unchanged evidence. Earlier
test counts in `docs/acceptance.md` are historical until this patch is verified.
