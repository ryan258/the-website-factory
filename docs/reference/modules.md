# What you can choose from

Written by `python3 scripts/schemas.py` from the files in `data/`. Edit those, not this page: CI fails when it is out of date.

39 modules in 117 layouts, 12 presets, 7 palettes and 5 font pairings. To see every layout drawn, run
`./wf open --workshop` and open `/site-kit/catalog/`.

## Modules

A section names a module, one of its layouts, and the key that holds its copy. Every item needs a `title` and `text`.
Optional fields are listed in `data/modules.json`.

| Module | What it does | Layouts | Needs | Each item also needs |
| --- | --- | --- | --- | --- |
| `hero` First impression | Choose a clear promise and a useful next step. | `split`, `centered`, `compact` | `title`, `intro`, `action` |  |
| `services` Services | Explain the work and who it helps. | `cards`, `rows`, `spotlight` | `title`, `items` |  |
| `work` Selected work | Show approved project imagery and context. | `gallery`, `editorial`, `tiles` | `title`, `items`, and a `work` page |  |
| `process` Process | Make the next steps easy to understand. | `steps`, `rows`, `timeline` | `title`, `items` |  |
| `about` About | Introduce the business in its own words. | `split`, `editorial`, `centered` | `title`, `intro`, `body` |  |
| `team` People | Show the accountable people behind the work. | `cards`, `rows`, `compact` | `title`, `items` |  |
| `faq` Questions | Answer real questions before the first conversation. | `accordion`, `open`, `columns` | `title`, `items` |  |
| `pricing` Scope & pricing | Explain what an engagement includes. | `cards`, `rows`, `table` | `title`, `items`, `notice` |  |
| `areas` Service areas | State confirmed coverage and travel boundaries. | `cards`, `rows`, `list` | `title`, `items`, `notice` |  |
| `testimonials` Client voices | Use attributed feedback only with permission. | `quotes`, `featured`, `list` | `title`, `items`, `notice` |  |
| `stats` At a glance | Give context for evidence-backed numbers. | `strip`, `cards`, `rows` | `title`, `items`, `notice` |  |
| `cta` Next step | Offer one clear action at the right moment. | `band`, `quiet`, `centered` | `title`, `intro`, `action` |  |
| `contact` Get in touch | Explain contact options and delivery state. | `panel`, `compact`, `rows` | `title`, `intro`, `items`, `notice` |  |
| `resources` Useful reading | Help visitors prepare and make decisions. | `cards`, `rows`, `directory` | `title`, `items` |  |
| `comparison` Compare options | Make scope differences easy to scan. | `table`, `cards`, `rows` | `title`, `items`, `notice` |  |
| `before-after` Before & after | Explain a transformation with visible context. | `panels`, `stacked`, `narrative` | `title`, `items`, `notice` |  |
| `features` Features & capabilities | Highlight key capabilities and tangible visitor benefits. | `grid`, `split`, `rows` | `title`, `items` |  |
| `logos` Proof & partners | Display partner marks, accreditations, or press mentions. | `grid`, `inline`, `list` | `title`, `items`, `notice` |  |
| `timeline` Timeline & milestones | Show progressive phases, project milestones, or history. | `vertical`, `cards`, `rows` | `title`, `items` |  |
| `bento` Bento highlights | Group proof points, key metrics, and features in a visual cluster. | `mosaic`, `compact`, `rows` | `title`, `items` |  |
| `fit` Is this right for you? | Help visitors recognize whether the service matches their needs. | `split`, `stacked`, `disclosures` | `title`, `intro`, `items`, `notice` | `group` (fit or alternative) |
| `inclusions` Included and outside scope | Prevent surprises by separating included work from separately agreed work. | `columns`, `stacked`, `disclosures` | `title`, `intro`, `items`, `notice` | `group` (included or excluded) |
| `preparation` Preparation checklist | Help a visitor arrive prepared for a conversation or appointment. | `checklist`, `ordered`, `cards` | `title`, `intro`, `items`, `notice` |  |
| `hours` Opening hours | Show the regular schedule and explain exceptions. | `table`, `list`, `cards` | `title`, `intro`, `items`, `notice` |  |
| `visit` Plan your visit | Answer practical arrival and access questions before someone travels. | `details`, `cards`, `rows` | `title`, `intro`, `items`, `notice` |  |
| `menu` Menu or service list | Let visitors compare specific items and clearly stated prices or scope. | `table`, `cards`, `list` | `title`, `intro`, `items`, `notice` | `value` |
| `events` Events and sessions | Explain what is happening, when, where, and how to participate. | `agenda`, `cards`, `rows` | `title`, `intro`, `items`, `notice` | `when`, `place` |
| `policies` Practical policies | Make important service conditions easy to find before a commitment. | `accordion`, `open`, `cards` | `title`, `intro`, `items`, `notice` |  |
| `glossary` Terms explained | Explain unfamiliar words where visitors need them. | `definitions`, `disclosures`, `cards` | `title`, `intro`, `items`, `notice` |  |
| `support` Help and support routes | Route existing customers to the right help without forcing one contact method. | `routes`, `steps`, `rows` | `title`, `intro`, `items`, `notice` | `url`, `link_label` |
| `project-brief` Project brief builder | Help visitors organize project details locally and choose an explicit handoff. | `wizard`, `sidebar`, `compact` | `title`, `intro`, `services`, `notice` |  |
| `announcements` Announcements | Explain a temporary change and the next useful action. | `cards`, `rows`, `spotlight` | `title`, `intro`, `items`, `notice` |  |
| `booking` Booking and next steps | Explain how to request, confirm, and prepare for an appointment. | `steps`, `cards`, `rows` | `title`, `intro`, `items`, `notice` |  |
| `delivery` Delivery and collection | Explain fulfilment options and what to check before arranging them. | `cards`, `definitions`, `table` | `title`, `intro`, `items`, `notice` | `value` |
| `access` Access and accommodations | Give concrete access information and a route to ask for an accommodation. | `cards`, `definitions`, `disclosures` | `title`, `intro`, `items`, `notice` |  |
| `eligibility` Eligibility and requirements | Explain participation requirements and how to ask about exceptions. | `cards`, `checklist`, `disclosures` | `title`, `intro`, `items`, `notice` |  |
| `downloads` Documents and downloads | Make supporting documents easy to identify before opening them. | `cards`, `rows`, `table` | `title`, `intro`, `items`, `notice` | `url`, `link_label`, `value` |
| `specifications` Specifications and details | Present concrete attributes with units and relevant limitations. | `definitions`, `table`, `cards` | `title`, `intro`, `items`, `notice` | `value` |
| `updates` Updates and changelog | Show dated changes with enough context to understand their effect. | `timeline`, `cards`, `rows` | `title`, `intro`, `items`, `notice` | `when` |

## Presets

Each one is a whole site to cut down. `./wf new` offers them.

| Preset | For | Pages | Home page, in order |
| --- | --- | --- | --- |
| `258webco` 258 Web Co. | business | `home`, `services`, `guides`, `website-pages`, `website-cost`, `own-your-domain`, `builder-or-custom`, `before-your-build`, `static-or-cms`, `contact`, `privacy` | hero/split → stats/strip → services/cards → process/steps → about/split → cta/band |
| `agency` The Website Factory | business | `home`, `services`, `contact`, `work`, `pricing`, `privacy` | hero/split → stats/strip → services/cards → work/gallery → bento/mosaic → process/steps → cta/band |
| `clinic` Willow Street Clinic | business | `home`, `services`, `about`, `contact`, `privacy` | hero/split → services/cards → preparation/checklist → hours/table → cta/band |
| `construction` Red Clay Earthworks | business | `home`, `services`, `work`, `about`, `estimate`, `contact`, `privacy` | hero/split → features/grid → services/cards → process/steps → work/gallery → areas/cards → faq/accordion → cta/band |
| `consultant` Northstar Advisory | business | `home`, `services`, `about`, `contact`, `privacy` | hero/centered → services/cards → about/editorial → process/steps → resources/cards → cta/band |
| `contractor` Cedar & Stone | business | `home`, `services`, `about`, `contact`, `privacy` | hero/split → services/cards → about/editorial → process/steps → areas/cards → cta/band |
| `creator-audio` Example Audio Project | creator | `home` | hero/centered → resources/cards → about/editorial |
| `creator-portfolio` Example Portfolio | creator | `home` | hero/centered → resources/cards → about/editorial |
| `creator-writer` Example Writer | creator | `home` | hero/centered → resources/cards → about/editorial |
| `local-service` Good Neighbor | business | `home`, `services`, `about`, `contact`, `privacy` | hero/split → services/cards → about/editorial → process/steps → areas/cards → updates/rows → cta/band |
| `nonprofit` Common Table Collective | business | `home`, `services`, `about`, `contact`, `privacy` | hero/split → announcements/spotlight → services/cards → support/routes → timeline/vertical → cta/band |
| `restaurant` Olive & Ember | business | `home`, `menu`, `about`, `contact`, `privacy` | hero/split → services/cards → menu/cards → hours/table → cta/band |

## Palettes

`--palette NAME` when you make a copy. `scripts/contrast.py` checks every one in light and dark.

| Palette | Good for |
| --- | --- |
| `studio` | Bold and friendly; the 258 Web Co. default |
| `forest` | Calm and natural: clinics, wellness, outdoor services |
| `harbor` | Clear and trustworthy: professional services, non-profits |
| `terracotta` | Warm and welcoming: restaurants, trades, local shops |
| `plum` | Distinctive and refined: studios, consultants, events |
| `earthworks` | Grounded and practical: construction, trades, and outdoor services |
| `newsprint` | Cream paper by day, ink-black by night; the 258 Web Co. editions |

## Font pairings

`--fonts NAME` when you make a copy. All are served from the site itself.

| Pairing | Good for |
| --- | --- |
| `modern` | Clean and neutral; the current default |
| `editorial` | Serious and trustworthy: consultants, clinics, professional services |
| `warm` | Characterful and welcoming: restaurants, studios, makers |
| `friendly` | Soft and approachable: local services, community groups |
| `readable` | Designed for low vision and easy reading: non-profits, public services |
