# Sculpt a client website

Follow [the agency delivery cycle](agency-workflow.md) in the master. Start from a complete preset, remove pages and components that do not earn their place, then confirm the brief and scope for the smaller site. The agency storefront is the default build. Run `python3 scripts/build.py --workshop --serve --port 1314` for internal planning at `http://127.0.0.1:1314/site-kit/`; workshop output goes to `public-workshop`.

The master includes twelve compositions: nine business presets (`agency`, `contractor`, `construction`, `consultant`, `local-service`, `clinic`, `restaurant`, `nonprofit`, `258webco`) and three creator starters (`creator-portfolio`, `creator-writer`, `creator-audio`), a project workspace at `/site-kit/`, a visual catalog at `/site-kit/catalog/`, and a source-driven Living Style Guide at `/site-kit/style-guide/`. The style guide details active color and typography tokens, client palettes, font pairings, atomic primitives, interactive tools (WCAG contrast checker, spacing playground, and preset homepage section composer), and page assembly patterns with interactive JSON configuration and rendered HTML snippets for live component variants. The catalog and style guide render the same components as the client sites. They are internal production surfaces. Review the selected client pages with the client. For studio positioning, visual identity, launch planning, and client sales/onboarding templates, see the [brand and marketing kit](brand/README.md).

In `/site-kit/`, **Start with a complete site** loads a preset's page plan, selected components, copy, calls to action, and accessibility guidance into the workspace. It opens directly in **Shape pages and copy**; remove unnecessary pages and sections first. The working title is optional, the brief can wait, and starter copy stays in draft. **Start with a blank plan** remains available for unusual projects that do not fit an existing composition.

## Start a separate copy

Run `python3 scripts/new_site.py --guided` (or `./wf new`) to answer lettered questions instead of typing options. Guided setup asks for the business name (and an optional shorter title name when the full name would push page titles past 60 characters), the destination folder, the starting preset, which pages to keep in menu order (validating required pages and internal links), colors, and fonts.

```sh
python3 scripts/new_site.py ../cedar-studio --name "Cedar Studio" --preset contractor
```

Choose `agency`, `contractor`, `construction`, `consultant`, `local-service`, `clinic`, `restaurant`, `nonprofit`, `258webco`, `creator-portfolio`, `creator-writer`, or `creator-audio`. The construction example starts with the earthworks palette and editorial font pairing; override either with `--palette` or `--fonts`. Other presets accept any name from `data/palettes.json` or `data/fonts.json` (defaulting to `modern` if unspecified). The destination must not exist. Copies include `.github/workflows/check.yml` for push verification and omit the workshop, unused presets, pages outside the selected composition, unrelated project images, generated output, dependencies, Git history, and historical acceptance evidence. Every copy starts with disabled delivery, `noindex`, an invalid example domain, and sample content.

The `construction` preset is a fictional example. It includes linked service-detail pages, linked project stories, process, coverage, FAQ, and contact pages, plus an `/estimate/` page with a local project brief. The brief stays in the current browser tab; visitors can copy or download it, or open an email draft after the owner replaces the example email. It does not submit or store answers. Sample construction images and copy remain clearly identified as illustrative.

## Compiling presets from the planning workshop

Exported project plans from `/site-kit/` can be converted directly into validated factory presets:

```sh
python3 scripts/from_plan.py path/to/plan.json --name "my-preset" --write
```

This compiles the planner JSON into `data/presets/<name>.json`, normalizes the page hierarchy (keeping `home` first and preserving the remaining planned order), injects mandatory hero headers and services, maps sections to schema contracts in `data/modules.json`, and validates the output against `scripts/factory.py` in memory, so a preview or a failed compile never changes `data/presets/`. `--write` refuses to replace an existing preset unless you add `--force`.

The compiler never invents facts. Missing copy in a plain plan is marked `To be confirmed`. Anything it adds or alters on its own (a missing home or contact page, a second hero, an unknown layout) is printed as "Changed by the compiler" and listed in the plan review. Structured starter fields are validated as supplied; missing business classifications or service choices stop compilation for correction. Replace each one with confirmed copy before client review.

- The compiler validates input structures against the plan JSON schema (`scripts/schemas.py`), reporting standard JSON path errors (e.g. `$.pages[0].sections: expected array`) for malformed fields while gracefully accepting planner backup exports.
- Sections may use the planner's names ("Introduction", "Services", "FAQ", …) or module keys (`hero`, `services`, `faq`). An unknown section type, or two pages that would share one address, stops the compile with an error instead of being dropped.
- New starter exports carry versioned section `content` objects, stable page keys and anchors, and theme choices. Edit item copy, image alternatives, secondary actions, and other details in their individual fields; the main Section copy control changes only the introduction or body paragraph. Compilation preserves all carried renderer fields. A required field left empty stops compilation.
- Older backups remain accepted. Structured item fields are retained, and original starter items are recovered from prose only when the complete prose matches the starter exactly. Edited legacy prose is parsed as edited text or rejected if ambiguous; it is never replaced merely because the item titles still match. Legacy backups cannot recover optional fields that were never exported.
- Export one project at a time for compilation. Multiple-project backups are rejected instead of silently choosing the first project.
- `--write` refuses to replace an existing preset. Choose another `--name`, or add `--force` to replace it on purpose.
- The written preset can start a client copy straight away: `python3 scripts/new_site.py ../client --name "Client" --preset <name>`.

Running without `--write` previews the validated preset JSON to stdout and validates completely in-memory, leaving existing preset files on disk untouched even if the plan shares a slug.

## Edit the composition

`data/factory.json` selects the preset. Its `workshop` flag controls whether the review catalog is included by the build helper. The selected `data/presets/<preset>.json` contains:

- `name`, `label`, and `tone`: the composition identity. Tone is `yellow`, `clay`, `sage`, or `blue`. `name` must match `name` in `data/site.yaml`.
- `palette` and `font_pairing` (optional): the starting theme for the client copy and workshop example. Construction selects `earthworks` and `editorial` by default; a scaffold command can override either choice.
- `approved_claims` (optional): claims the business has confirmed. See `scripts/claims.py`.
- `contact_form` (optional): enquiry form wording for a client copy: `heading`, `company_label`, `company_help`, `type_label`, `type_placeholder`, `type_help`, `budget_label`, `budget_placeholder`, `budgets`, `budget_help`, `message_label`, `message_help`, `submit`, `preview_notice`, `disabled_note`. Written to the copy's `data/contact.yaml`; omitted keys keep the default wording. An empty `budgets` list (`[]`) removes the budget question, as the clinic, restaurant and nonprofit starters do. Field names stay fixed for the endpoint. The thank-you page takes its wording from the front matter of `content/contact/received.md`: `eyebrow`, `heading` and `body` once the form is on, `preview_heading` and `preview_body` while it is off.
- `strings` (optional): fixed wording the templates add, such as table headings, "View %s" links and step 2 of the project brief. `data/strings.json` holds the defaults; list only the ones to change. A default with `%s` needs exactly one `%s`, where the item's name goes. Construction uses this to ask about the site.
- `pages`: page title, description, and ordered section declarations. `home` and `contact` are required, and some page must include a `services` section (the contact form offers its items).
- `sections`: the editorial content referenced by those declarations.

For example, an About section can be inserted after services:

```json
{"module": "about", "variant": "editorial", "content": "about"}
```

The first section must be the page's only `hero`. Reorder subsequent entries to change the visitor journey. Remove an entry to omit that section. Multiple instances may reference different content keys; their HTML identifiers remain unique. Remove a page from `pages` to exclude its content tree during a helper build. Remove or rewrite links to that page at the same time; validation rejects unresolved references. A direct Hugo build fails when an existing content page has no composition; use the build helper for selected-page output.

A page's `title`, optional `seo_title` and `description` in the preset control browser metadata. Its sections control what visitors see. Detail pages (a service, a project) use their own Markdown front matter. Update both when changing a page's purpose. `data/site.yaml` controls the real client identity, font, base light/dark palettes, contact details, and navigation labels. Preset tones style workshop previews and initialize the client's accent color when scaffolding. Edit `theme.accent` in the client copy for its final brand color.

`data/modules.json` documents each module's variants, required and optional fields, and page dependencies. The work module requires the work page. Image references must resolve to local assets. Module links (`url` fields) accept three kinds of address, and validation checks each one:

- **A local page:** `/services/`. The page must be in the preset.
- **A spot on a page:** `/services/#questions`. A section on that page must declare the anchor, like this: `{"module": "faq", "variant": "accordion", "content": "faq", "anchor": "questions"}`. Anchors are lowercase words joined by hyphens. They must not end in a number, and each one is used once per page. A section without an anchor keeps its automatic id.
- **Email or phone:** `mailto:hello@example.com` or `tel:+1 312 555 0100`. The address must be valid, and a phone number needs 7 to 15 digits. On an item, the item's text becomes the clickable link.

Other addresses are rejected, including outside websites and `javascript:`. The output check also fails on any invalid email or phone link. It fails, too, if Hugo replaced a link it judged unsafe (`#ZgotmplZ`).

The helper validates configuration before building and renders into an isolated temporary destination. Successful builds reconcile only files recorded in the previous build manifest. Existing untracked assets (`.html`, `.js`, `.css`, `.map`) that would otherwise remain in the destination block the build; choose an empty output directory rather than leaving unknown assets in place. Never use a source directory as the output destination.

## Content and delivery review

The workshop deliberately demonstrates testimonial, statistic, and pricing layouts with conspicuous sample notices. The default compositions omit testimonial endorsements. Replace or omit sample people, claims, service areas, and offers before using a site as a real business website. A new name does not approve the other text.

Client contact pages retain the existing accessible form. Its service choices come from the selected preset's `services` section, so the form and the Services page can never disagree; budget choices and any form wording come from `data/contact.yaml`, which a copy takes from the preset's `contact_form`. Keep budgets in step with any prices you publish. A preview never sends a message. The endpoint accepts a submission only when the deployment declares its own storage and sets `ENQUIRY_ENABLED = "true"`, and it acknowledges receipt only after the durable write succeeds; a client copy is scaffolded with neither, so it cannot write into another site's enquiry store. A Cloudflare Pages Function (`functions/api/contact.js`) provides durable enquiry storage in KV with 90-day retention, IP rate limiting, and an optional Cloudflare Turnstile spam check (`TURNSTILE_SECRET` + `turnstileSiteKey`, with a per-page CSP rule on `/contact/` only), documented in `docs/cloudflare-setup.md`, and actual receipt remains an external acceptance step.

## Review and verify
 
```sh
./wf facts          # Fill confirmed business details in data/site.yaml
./wf check          # Build, generated output checks, strict claims
./wf status         # Plain-text summary of build freshness, placeholders, and review (--json for full output)
./wf approve --by Ryan # Record owner content review approval
```

Low-level commands remain available:

```sh
python3 scripts/factory.py
python3 scripts/build.py
python3 scripts/check_site.py
python3 scripts/claims.py
npm test            # all unit and contract tests
npm run lint
sh scripts/check_contact.sh
python3 scripts/build.py --workshop
node scripts/check_workshop.cjs && node scripts/check_components.cjs && node scripts/check_workflow.cjs
```

Use the targeted browser checks documented in the README for changed routes. Check narrow screens, keyboard use, both color modes, and a no-JavaScript visit. Performance reports and automated accessibility results apply only to the measured output, never every future composition.

For a client meeting, open the master workshop, choose a business composition, and use the catalog to discuss which sections earn a place. Business demo previews are intentionally contact-disabled; the master header identifies the factory and provides a route back to the catalog. Client copies use their own branding. See [roadmap.md](../roadmap.md) for strategic direction and planned priorities, [CHANGELOGS.md](../CHANGELOGS.md) for completed milestones, [operator-guide.md](operator-guide.md) for daily operations, and [acceptance.md](acceptance.md) for measured verification limits.
