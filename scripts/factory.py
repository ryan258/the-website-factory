#!/usr/bin/env python3
"""Validate and scaffold the declarative website factory using only the standard library."""

import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from report import Issue

ROOT = Path(__file__).resolve().parents[1]
# mailto: and tel: links must hold something a visitor can actually use.
EMAIL = re.compile(r'[^@\s/?#:]+@[^@\s/?#:]+\.[a-zA-Z]{2,}')
TEL = re.compile(r'\+?[(0-9][0-9 ().-]{5,}')
ANCHOR = re.compile(r'[a-z][a-z0-9-]*')


def contact_link_error(url):
    """None if url is a usable mailto: or tel: link, else the reason it is not."""
    if url.startswith('mailto:'):
        return None if EMAIL.fullmatch(url[7:]) else f'mailto link needs one valid email address: {url}'
    digits = re.sub(r'\D', '', url[4:])
    return (
        None
        if TEL.fullmatch(url[4:]) and 7 <= len(digits) <= 15
        else f'tel link needs a phone number of 7-15 digits: {url}'
    )


def read(path):
    try:
        return json.loads(path.read_text())
    except ValueError as error:
        # json's own message has a line and column but no file, and a site has many JSON files.
        raise ValueError(f'{path}: not valid JSON ({error})') from None


def yaml_scalar(raw):
    """One-line YAML scalar: "double" (JSON escapes), 'single' ('' is a quote), or plain with an optional # comment."""
    raw = raw.strip()
    if raw.startswith('"'):
        return json.loads(raw[: raw.rindex('"') + 1])
    if raw.startswith("'"):
        return raw[1 : raw.rindex("'")].replace("''", "'")
    return re.sub(r'\s+#.*$', '', raw)


def candidate_errors(slug, preset, root=ROOT):
    """The errors that concern one unsaved preset, leaving out the other presets' own mistakes.

    validate stops at a file it cannot read or a preset with the wrong shape, before it reaches this one.
    Those errors are returned too, or a preset nobody checked would look valid."""
    errors = validate(root, extra_presets={slug: preset})
    own = [e for e in errors if e.startswith((f'{slug}:', f'{slug}/'))]

    def stopped(error):
        if isinstance(error, Issue):
            return error.code in ('CONFIG_SHAPE_INVALID', 'PRESET_SHAPE_INVALID') and ': expected ' in error
        return not error.startswith('data/site.yaml')  # an unreadable file; font_errors are plain text too but never stop it

    return own or [e for e in errors if stopped(e)]


def validate(root=ROOT, workshop=None, extra_presets=None):
    errors = []

    def fail(message, code, path=None, hint=None):
        """Record an error with its code, a JSON pointer into the preset, and what to do about it."""
        errors.append(Issue(message, code, path, hint))

    try:
        config = read(root / 'data/factory.json')
        if not isinstance(config, dict):
            return [
                Issue(
                    'data/factory.json: expected object',
                    'CONFIG_SHAPE_INVALID',
                    '',
                    'use an object with preset and workshop',
                )
            ]
        if workshop is not None:
            config['workshop'] = workshop
        registry = read(root / 'data/modules.json')
        profiles = {p.stem: read(p) for p in (root / 'data/presets').glob('*.json')}
        if extra_presets:
            profiles.update(extra_presets)
        examples = read(root / 'data/examples.json') if config.get('workshop') else {}
        tones = read(root / 'data/tones.json')
        palettes = read(root / 'data/palettes.json')
        font_pairings = read(root / 'data/fonts.json')
    except (OSError, ValueError) as error:
        return [str(error)]
    # Shape errors must stop before semantic rules index nested objects or hash keys.
    from schemas import preset_schema, validate as validate_shape

    shape = preset_schema(registry, tones, palettes, font_pairings)
    # Missing fields, empty text and unknown keys. The rules below name most of these with a
    # sharper code and pointer, so these are reported per preset when those rules found nothing.
    leftover = {}
    for slug, profile in profiles.items():
        for problem in validate_shape(profile, shape):
            if ': expected ' in problem:
                fail(
                    f'{slug}: {problem}',
                    'PRESET_SHAPE_INVALID',
                    '',
                    'repair the named field before semantic validation',
                )
            else:
                leftover.setdefault(slug, []).append(f'{slug}: {problem}')
    if errors:
        return errors
    if config.get('preset') not in profiles:
        fail(
            'data/factory.json: unknown selected preset',
            'PRESET_UNKNOWN',
            '/preset',
            'set "preset" to a file name in data/presets/',
        )
    if type(config.get('workshop')) is not bool:
        fail(
            'data/factory.json: workshop must be true or false',
            'CONFIG_WORKSHOP_INVALID',
            '/workshop',
            'use true or false',
        )
    # The header, footer, titles, and structured data read data/site.yaml, while the pages read
    # the preset. A mismatch published one business's pages under another's name, so it fails.
    named = (
        re.search(r'(?m)^name:\s*(.+?)\s*$', (root / 'data/site.yaml').read_text())
        if (root / 'data/site.yaml').is_file()
        else None
    )
    site_name = yaml_scalar(named.group(1)) if named else None
    errors += font_errors(root)
    logo = re.search(r'(?m)^logo:[ \t]*(.*)$', (root / 'data/site.yaml').read_text())
    logo = yaml_scalar(logo.group(1)) if logo else ''
    if logo and not (re.fullmatch(r'images/[\w./-]+\.(?:svg|png|webp|jpe?g)', logo) and '..' not in logo and (root / 'assets' / logo).is_file()):
        fail(f'data/site.yaml: logo {logo!r} must be an image file under assets/images/', 'SITE_LOGO_INVALID', None,
             'put the file in assets/images/ and set logo: "images/<file>"')
    # The same rule as layouts/partials/validate-site.html, so ./wf status and the build agree.
    menu = re.search(r'(?m)^navigation:.*(?:\n[ \t]+.*)*', (root / 'data/site.yaml').read_text())
    for raw in re.findall(r'"?\burl"?:\s*("(?:[^"\\]|\\.)*"|\'[^\']*\'|[^\s,}\]]+)', menu.group(0) if menu else ''):
        url = yaml_scalar(raw)
        if not re.fullmatch(r'/([^/\\].*)?|https://[^\s/]+\.\S+', url):
            fail(f'data/site.yaml: a menu link must be a local path or a full https:// address: {url}', 'SITE_MENU_LINK_INVALID', None,
                 'use "/page/", "/page/#section" or "https://example.com/..."')
    if config.get('preset') in profiles and site_name != profiles[config['preset']].get('name'):
        preset_name = profiles[config['preset']].get('name')
        fail(
            f"data/site.yaml: name {site_name!r} must match the selected preset's name {preset_name!r}",
            'SITE_NAME_MISMATCH',
            None,
            f'set "name" in data/site.yaml to {preset_name!r}, or rename the preset',
        )

    def check_content(module, content, label, profile=None, at=None):
        def loc(*parts):
            return None if at is None else at + ''.join(f'/{part}' for part in parts)

        if not isinstance(content, dict):
            fail(
                f'{label}: content must be an object',
                'CONTENT_TYPE_INVALID',
                loc(),
                'this section needs a content object',
            )
            return
        types = [e for e in validate_shape(content, shape['$defs'][f'content-{module}'], shape) if ': expected ' in e]
        if types:
            for problem in types:
                fail(f'{label}: {problem}', 'CONTENT_TYPE_INVALID', loc(), 'repair the named content type')
            return
        for field in registry[module]['required']:
            if not content.get(field):
                fail(
                    f'{label}: missing required field {field}',
                    'CONTENT_FIELD_MISSING',
                    loc(field),
                    f'add "{field}" to this content',
                )
        for field in ('title', 'intro', 'body', 'notice', 'label', 'aside', 'note', 'image', 'imageAlt'):
            if field in content and not isinstance(content[field], str):
                fail(f'{label}: {field} must be text', 'CONTENT_TYPE_INVALID', loc(field), 'use a text value')
        if content.get('image') and isinstance(content['image'], str):
            image = Path(content['image'])
            if image.is_absolute() or '..' in image.parts or not (root / 'assets' / image).is_file():
                fail(
                    f'{label}: missing or unsafe image {image}',
                    'CONTENT_IMAGE_INVALID',
                    loc('image'),
                    'use a file under assets/, such as images/name.webp',
                )
            if not isinstance(content.get('imageAlt'), str) or not content['imageAlt'].strip():
                fail(
                    f'{label}: image needs descriptive imageAlt text',
                    'CONTENT_IMAGE_ALT_MISSING',
                    loc('imageAlt'),
                    'describe what the image shows',
                )
        if module == 'project-brief':
            options = content.get('services')
            if (
                not isinstance(options, list)
                or not options
                or not all(isinstance(option, str) and option.strip() for option in options)
            ):
                fail(
                    f'{label}: services must be a nonempty list of service names',
                    'CONTENT_TYPE_INVALID',
                    loc('services'),
                    'list the services a visitor can pick',
                )
            elif len(set(options)) != len(options):
                fail(
                    f'{label}: services must not contain duplicates',
                    'CONTENT_ITEM_INVALID',
                    loc('services'),
                    'remove the repeated service names',
                )
            elif profile:
                offered = set()
                for page in profile.get('pages', {}).values():
                    for section in page.get('sections', []) if isinstance(page, dict) else []:
                        if section.get('module') == 'services':
                            data = profile.get('sections', {}).get(section.get('content'), {})
                            offered.update(
                                item.get('title') for item in data.get('items', []) if isinstance(item, dict)
                            )
                missing = set(options) - offered
                if missing:
                    fail(
                        f'{label}: project brief includes services absent from the site catalog: {", ".join(sorted(missing))}',
                        'CONTENT_SERVICE_UNKNOWN',
                        loc('services'),
                        'use titles from the services module, or add those services there',
                    )
        if 'items' in registry[module]['required']:
            if not isinstance(content.get('items'), list) or not content['items']:
                fail(
                    f'{label}: items must be a nonempty list',
                    'CONTENT_ITEM_INVALID',
                    loc('items'),
                    'add at least one item with a title and text',
                )
                return
            for i, item in enumerate(content['items']):
                if not isinstance(item, dict) or not all(
                    isinstance(item.get(k), str) and item[k].strip() for k in ('title', 'text')
                ):
                    fail(
                        f'{label}: item {i + 1} needs title and text',
                        'CONTENT_ITEM_INVALID',
                        loc('items', i),
                        'give this item a title and text',
                    )
                    continue
                for field in registry[module].get('item_required', []):
                    if not isinstance(item.get(field), str) or not item[field].strip():
                        fail(
                            f'{label}: item {i + 1} needs {field}',
                            'CONTENT_ITEM_INVALID',
                            loc('items', i, field),
                            f'add "{field}" to this item',
                        )
                for field, choices in registry[module].get('item_choices', {}).items():
                    if item.get(field) not in choices:
                        fail(
                            f'{label}: item {i + 1} has unsupported {field}',
                            'CONTENT_ITEM_CHOICE_INVALID',
                            loc('items', i, field),
                            f'choose one of: {", ".join(map(str, choices))}',
                        )
                if module == 'comparison' and not all(item.get(k) for k in ('scope', 'best')):
                    fail(
                        f'{label}: comparison needs scope and best',
                        'CONTENT_ITEM_INVALID',
                        loc('items', i),
                        'add "scope" and "best" to this item',
                    )
                if item.get('image') and module != 'work':
                    fail(
                        f'{label}: item {i + 1} has an image, but the {module} section does not show item images',
                        'CONTENT_IMAGE_UNSUPPORTED',
                        loc('items', i, 'image'),
                        'remove "image", or show the picture in a work section, or in a hero or about section',
                    )
                if item.get('image'):
                    image = Path(item['image'])
                    if image.is_absolute() or '..' in image.parts or not (root / 'assets' / image).is_file():
                        fail(
                            f'{label}: missing or unsafe image {image}',
                            'CONTENT_IMAGE_INVALID',
                            loc('items', i, 'image'),
                            'use a file under assets/, such as images/name.webp',
                        )
                    if 'imageAlt' in item and not isinstance(item['imageAlt'], str):
                        fail(
                            f'{label}: item {i + 1} imageAlt must be text',
                            'CONTENT_TYPE_INVALID',
                            loc('items', i, 'imageAlt'),
                            'use a text value',
                        )
        for field in ('action', 'secondary'):
            if field in content and (
                not isinstance(content[field], dict) or not content[field].get('label') or not content[field].get('url')
            ):
                fail(
                    f'{label}: {field} needs label and url',
                    'CONTENT_ACTION_INVALID',
                    loc(field),
                    'give the button a "label" and a "url"',
                )

        def links(value, where):
            if isinstance(value, dict):
                for key, val in value.items():
                    if key == 'url':
                        here = loc(*where, key)
                        if not isinstance(val, str):
                            fail(f'{label}: URL must be text', 'CONTENT_ACTION_INVALID', here, 'use a text address')
                            continue
                        if val.startswith(('mailto:', 'tel:')):
                            problem = contact_link_error(val)
                            if problem:
                                fail(
                                    f'{label}: {problem}',
                                    'CONTENT_CONTACT_LINK_INVALID',
                                    here,
                                    'use one valid email address, or a phone number of 7-15 digits',
                                )
                            continue
                        parsed = urlsplit(val)
                        if (
                            parsed.scheme == 'https'
                            and parsed.hostname
                            and not parsed.username
                            and not parsed.password
                            and not any(c.isspace() for c in val)
                        ):
                            continue
                        if (
                            parsed.scheme
                            or parsed.netloc
                            or not val.startswith('/')
                            or '..' in parsed.path.split('/')
                            or parsed.query
                            or (parsed.fragment and not ANCHOR.fullmatch(parsed.fragment))
                        ):
                            fail(
                                f'{label}: module links must be local page paths, https:, mailto:, or tel: {val}',
                                'CONTENT_LINK_INVALID',
                                here,
                                'use a local path or a credential-free HTTPS, mailto: or tel: address',
                            )
                            continue
                        parts = parsed.path.strip('/').split('/')
                        page = parts[0] or 'home'
                        if profile and page not in profile['pages']:
                            fail(
                                f'{label}: link to omitted page {val}',
                                'CONTENT_LINK_INVALID',
                                here,
                                f'add a "{page}" page, or point the link at a page that exists',
                            )
                        elif profile and parsed.fragment and isinstance(profile['pages'][page], dict):
                            # A deep link must land on a section that declares that anchor.
                            declared = {
                                s.get('anchor')
                                for s in profile['pages'][page].get('sections', [])
                                if isinstance(s, dict)
                            }
                            if parsed.fragment not in declared:
                                fail(
                                    f'{label}: link to missing anchor {val}; add "anchor": "{parsed.fragment}" to a section on that page',
                                    'CONTENT_ANCHOR_INVALID',
                                    here,
                                    f'add "anchor": "{parsed.fragment}" to a section on the {page} page',
                                )
                        path = root / 'content' / parsed.path.strip('/')
                        # The build writes a missing page file for any page the preset declares.
                        if page != 'home' and not (profile and page in profile['pages'] and len(parts) == 1) and not any(
                            p.is_file() for p in [path / '_index.md', path / 'index.md', path.with_suffix('.md')]
                        ):
                            fail(
                                f'{label}: link has no content page: {val}',
                                'CONTENT_LINK_INVALID',
                                here,
                                f'add content/{parsed.path.strip("/")}/_index.md, or change the link',
                            )
                    else:
                        links(val, where + (key,))
            elif isinstance(value, list):
                for n, item in enumerate(value):
                    links(item, where + (n,))

        links(content, ())

    for slug, profile in profiles.items():
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', slug):
            fail(
                f'Invalid preset identifier {slug}',
                'PRESET_KEY_INVALID',
                None,
                'use lowercase letters, digits, and hyphens',
            )
        for field, choices in [
            ('site_type', ('business', 'creator')),
            ('contact_mode', ('inquiry', 'email', 'link', 'off')),
        ]:
            if field in profile and profile[field] not in choices:
                fail(
                    f'{slug}: unsupported {field}',
                    'PRESET_MODE_INVALID',
                    f'/{field}',
                    'choose one of: ' + ', '.join(choices),
                )
        approved = profile.get('approved_claims', [])
        if not isinstance(approved, list) or not all(isinstance(a, str) and a.strip() for a in approved):
            fail(
                f'{slug}: approved_claims must be a list of text',
                'PRESET_CLAIMS_INVALID',
                '/approved_claims',
                'use a list of the exact texts the business confirmed',
            )
        if profile.get('tone') not in tones:
            fail(
                f"{slug}: unknown tone; choose one of {', '.join(tones)}",
                'PRESET_TONE_UNKNOWN',
                '/tone',
                f'choose one of: {", ".join(tones)}',
            )
        if profile.get('palette') and profile['palette'] not in palettes:
            fail(
                f"{slug}: unknown palette; choose one of {', '.join(palettes)}",
                'PRESET_PALETTE_UNKNOWN',
                '/palette',
                f'choose one of: {", ".join(palettes)}',
            )
        if profile.get('font_pairing') and profile['font_pairing'] not in font_pairings:
            fail(
                f"{slug}: unknown font pairing; choose one of {', '.join(font_pairings)}",
                'PRESET_FONT_PAIRING_UNKNOWN',
                '/font_pairing',
                f'choose one of: {", ".join(font_pairings)}',
            )
        if not isinstance(profile.get('pages'), dict) or not isinstance(profile.get('sections'), dict):
            fail(
                f'{slug}: pages and sections must be objects',
                'PRESET_SHAPE_INVALID',
                '',
                'a preset needs a "pages" object and a "sections" object',
            )
            continue
        creator = profile.get('site_type', 'business') == 'creator'
        contact_mode = profile.get('contact_mode', 'off' if creator else 'inquiry')
        required_pages = ('home', 'contact') if contact_mode == 'inquiry' else ('home',)
        if not all(k in profile['pages'] for k in required_pages):
            fail(
                f'{slug}: required pages: {", ".join(required_pages)}',
                'PRESET_REQUIRED_PAGE_MISSING',
                '/pages',
                'add the missing required pages',
            )
        # The contact form offers the services module's own items as project types, whatever
        # content key it references. Without one there is nothing to offer, so fail here.
        if contact_mode == 'inquiry' and not any(
            s.get('module') == 'services'
            for page in profile['pages'].values()
            if isinstance(page, dict)
            for s in (page.get('sections') or [])
            if isinstance(s, dict)
        ):
            fail(
                f'{slug}: a services module is required somewhere; the contact form offers its items as project types',
                'PRESET_SERVICES_MISSING',
                '/pages',
                'add a "services" section to one page',
            )
        for key, page in profile['pages'].items():
            if not re.fullmatch(r'[a-z][a-z0-9-]*', key):
                fail(
                    f'{slug}: invalid page key {key}',
                    'PRESET_KEY_INVALID',
                    f'/pages/{key}',
                    'use lowercase words joined by hyphens',
                )
            if not isinstance(page, dict):
                fail(
                    f'{slug}/{key}: page must be an object',
                    'CONTENT_TYPE_INVALID',
                    f'/pages/{key}',
                    'a page needs a title, a description, and sections',
                )
                continue
            sections = page.get('sections')
            if not isinstance(sections, list) or not sections or not all(isinstance(s, dict) for s in sections):
                fail(
                    f'{slug}/{key}: sections must be a nonempty list of objects',
                    'CONTENT_TYPE_INVALID',
                    f'/pages/{key}/sections',
                    'give the page at least one section',
                )
                continue
            if not all(page.get(k) for k in ('title', 'description')):
                fail(
                    f'{slug}/{key}: title and description required',
                    'PAGE_METADATA_MISSING',
                    f'/pages/{key}',
                    'add a "title" and a "description"',
                )
            if sections[0].get('module') != 'hero' or sum(s.get('module') == 'hero' for s in sections) != 1:
                fail(
                    f'{slug}/{key}: exactly one hero must be first',
                    'PRESET_HERO_POSITION',
                    f'/pages/{key}/sections',
                    'make the first section a hero and use no other hero on the page',
                )
            anchors = [s['anchor'] for s in sections if 'anchor' in s]
            for anchor in anchors:
                if not isinstance(anchor, str) or not ANCHOR.fullmatch(anchor) or re.fullmatch(r'.*-\d+', anchor):
                    fail(
                        f'{slug}/{key}: anchor {anchor!r} must be lowercase words joined by hyphens, not ending in a number',
                        'CONTENT_ANCHOR_INVALID',
                        f'/pages/{key}/sections',
                        'use lowercase words joined by hyphens',
                    )
            if len(set(map(str, anchors))) != len(anchors):
                fail(
                    f'{slug}/{key}: two sections share an anchor',
                    'CONTENT_ANCHOR_INVALID',
                    f'/pages/{key}/sections',
                    'give each section its own anchor',
                )
            for n, section in enumerate(sections):
                module = section.get('module')
                label = f'{slug}/{key}/{module}'
                at = f'/pages/{key}/sections/{n}'
                if module not in registry:
                    fail(
                        f'{label}: unknown module',
                        'MODULE_UNKNOWN',
                        f'{at}/module',
                        f'choose one of: {", ".join(registry)}',
                    )
                    continue
                if section.get('variant') not in registry[module]['variants']:
                    fail(
                        f'{label}: unknown variant',
                        'MODULE_VARIANT_UNKNOWN',
                        f'{at}/variant',
                        f'choose one of: {", ".join(registry[module]["variants"])}',
                    )
                for dependency in registry[module].get('dependencies', []):
                    if dependency not in profile['pages']:
                        fail(
                            f'{label}: requires page {dependency}',
                            'MODULE_DEPENDENCY_MISSING',
                            f'{at}/module',
                            f'add a "{dependency}" page, or remove this section',
                        )
                content_key = section.get('content')
                if not isinstance(profile['sections'].get(content_key), dict):
                    fail(
                        f'{label}: content must be an object',
                        'CONTENT_TYPE_INVALID',
                        f'{at}/content',
                        f'add "{content_key}" to "sections", or point "content" at an entry that exists'
                        if content_key
                        else 'set "content" to the name of an entry in "sections"',
                    )
                    continue
                check_content(module, profile['sections'][content_key], label, profile, at=f'/sections/{content_key}')
    errors += unreachable_pages(root, config.get('preset'), profiles.get(config.get('preset')))
    if not errors and config.get('preset') in profiles:
        errors += fact_disagreements(root, config['preset'], profiles[config['preset']])
    for module, content in examples.items():
        if module not in registry:
            fail(f'Unknown catalog module {module}', 'MODULE_UNKNOWN', None, f'choose one of: {", ".join(registry)}')
        else:
            check_content(module, content, f'catalog/{module}')
    semantic_slugs = {str(e).split(':', 1)[0] for e in errors}
    for slug, problems in leftover.items():
        if slug not in semantic_slugs:
            for problem in problems:
                fail(problem, 'PRESET_SHAPE_INVALID', '', 'repair the named field')
    return errors


def unreachable_pages(root, slug, profile):
    """Pages of the selected site that no menu, button or text links to. A visitor can never find one."""
    site = Path(root) / 'data/site.yaml'
    if not profile or not site.is_file() or not all(isinstance(p, dict) for p in profile['pages'].values()):
        return []
    linked = internal_links(profile) | internal_links(site.read_text())
    linked |= {url for page in retained_details(Path(root) / 'content', profile)[0] for url in internal_links(page.read_text())}
    return [
        Issue(
            f'{slug}: nothing links to the page /{key}/',
            'PAGE_UNREACHABLE',
            f'/pages/{key}',
            f'add {{label, url: "/{key}/"}} to navigation in data/site.yaml, or link to it from another page',
        )
        for key in profile['pages']
        if key not in ('home', 'privacy') and not linked & {f'/{key}/', f'/{key}'}  # the footer links privacy
    ]


# A contact section repeats these site.yaml facts as page copy, under one of these item titles.
FACT_ITEMS = {'email': ('email', 'e-mail', 'email address', 'e-mail address'), 'phone': ('phone', 'telephone', 'tel', 'phone number', 'telephone number'),
              'hours': ('hours', 'opening hours', 'office hours')}


def fact_items(profile):
    """(fact key, item) for each contact-section item that states a site.yaml fact."""
    used = {spec['content'] for page in profile['pages'].values() for spec in page['sections'] if spec['module'] == 'contact'}
    for content in used:
        for item in profile['sections'].get(content, {}).get('items', []):
            title = str(item.get('title', '')).strip().lower() if isinstance(item, dict) else ''
            for key, titles in FACT_ITEMS.items():
                if title in titles:
                    yield key, item


def fact_disagreements(root, slug, profile):
    """The email or phone on the contact page must be the one in data/site.yaml (footer, search data).

    Phone numbers match on their last seven digits, so a missing country code or an extension is not
    a disagreement. ponytail: the facts still live in two files, kept in step by ./wf facts and
    checked here. Hours are prose in both places, so they are synced but not compared. One facts
    object that the templates read directly is the full fix (review R1)."""
    text = (Path(root) / 'data/site.yaml').read_text()

    def fact(key):
        found = re.search(rf'(?m)^{key}:[ \t]*(.*)$', text)
        return yaml_scalar(found.group(1)).strip().lower() if found else ''

    def digits(value):
        return re.sub(r'\D', '', value)

    # An extension is not part of the number: "555-0142 ext. 12" is still 555-0142.
    email, phone = fact('email'), digits(re.sub(r'\s*(?:x|ext\.?|extension)\s*\d+\s*$', '', fact('phone')))[-7:]
    problems = []
    for key, item in fact_items(profile):
        shown, link = str(item.get('text', '')).lower(), str(item.get('url', '')).lower()
        if key == 'email' and email and not email.endswith('@example.invalid'):
            named = re.findall(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+', shown)
            wrong = named and email not in named or link.startswith('mailto:') and link[7:] != email
        elif key == 'phone' and phone:
            # Opening times such as "8.00-17.00" are digits too, but not a number to ring.
            named = any(len(digits(run)) >= 7 for run in re.findall(r'\d[\d\s().-]{5,}\d', re.sub(r'\b\d{1,2}[.:]\d{2}\b', ' ', shown)))
            wrong = named and phone not in digits(shown) or link.startswith('tel:') and digits(link)[-7:] != phone
        else:
            continue
        if wrong:
            problems.append(
                Issue(
                    f'{slug}: the contact page item {item["title"]!r} does not match the {key} in data/site.yaml',
                    'FACTS_DISAGREE',
                    None,
                    'run ./wf facts, which sets the text and the link together',
                )
            )
    return problems


def page_file(key, page, name):
    """(path under content/, text) of the small file Hugo needs before it renders a preset page."""
    # The preset's own page description is the authoritative one; head.html, llms.txt and the
    # sitemap all read it from here. Only fall back to sample wording when the preset omits it.
    description = (
        page.get('description') or ''
    ).strip() or f"{name}: {page['title'].lower()} and sample information. Content awaits business review."
    return (
        '_index.md' if key == 'home' else f'{key}/_index.md',
        json.dumps(dict(title=page['title'], description=description), indent=2) + '\n',
    )


def add_missing_pages(content_root, profile):
    """Give every preset page its content file. Without one Hugo silently skips the page."""
    for key, page in profile['pages'].items():
        file, text = page_file(key, page, profile['name'])
        path = Path(content_root) / file
        if not path.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)


def site_block(text, key):
    """The match for the one top-level `key:` of site.yaml: its line, then every indented line under it.

    ponytail: site.yaml is edited as text, since PyYAML is not on a bare machine and a parser would
    drop the file's comments. So the two ways text editing goes wrong are refused out loud instead:
    a key that is missing or repeated (the edit would silently do nothing, or too much), and a blank
    line inside the block (the lines after it would be left behind as broken YAML)."""
    found = list(re.finditer(r'(?m)^' + re.escape(key) + r':.*(?:\n|\Z)(?:[ \t]+.*(?:\n|\Z))*', text))
    if len(found) != 1:
        raise ValueError(f'data/site.yaml needs exactly one top-level "{key}:" and has {len(found)}.')
    if re.match(r'(?:[ \t]*\n)+[ \t]+\S', text[found[0].end():]):
        raise ValueError(f'data/site.yaml: remove the blank line inside the "{key}:" block, then run this again.')
    return found[0]


def replace_block(text, key, value):
    """Set a top-level site.yaml key to one-line JSON, whether it is currently a block or already
    one line (a copy can be re-sculpted with another preset, which runs this twice)."""
    block = site_block(text, key)
    return text[: block.start()] + key + ': ' + json.dumps(value) + '\n' + text[block.end() :]


def internal_links(value):
    """Every site-internal path anywhere in a JSON-ish structure, fragments and queries removed.

    Walking the whole structure instead of naming fields means action, secondary, item and any
    field added later all count as links, so a detail page is never dropped because the link
    that reaches it lives in a field this function had not heard of."""
    found = set()

    def walk(node):
        if isinstance(node, dict):
            for item in node.values():
                walk(item)
        elif isinstance(node, (list, tuple)):
            for item in node:
                walk(item)
        elif isinstance(node, str):
            # The string itself (a JSON field), a Markdown link target, or a quoted path in YAML
            # front matter. Over-retaining is the safe direction: a path only counts once it
            # matches a page that actually exists.
            for raw in [node] + re.findall(r'\]\(([^)\s]+)\)', node) + re.findall(r'["\'](/[^"\'\s]*)["\']', node):
                if raw.startswith('/'):
                    path = re.split(r'[#?]', raw, maxsplit=1)[0]
                    # "/services/audit" and "/services/audit/" are one page. Without this, a link
                    # written without the slash passed validation and then pruned its own page.
                    found.add(path if path.endswith('/') or '.' in path.rsplit('/', 1)[-1] else path + '/')

    walk(value)
    return found


IMAGE_REF = re.compile(r'images/[\w./-]+\.(?:png|webp|jpe?g|svg|avif)')


def referenced_assets(profile, content_root):
    """Every images/... path the preset or any remaining content file refers to."""
    found = set(IMAGE_REF.findall(json.dumps(profile)))
    root = Path(content_root)
    if root.is_dir():
        for page in root.rglob('*.md'):
            found |= set(IMAGE_REF.findall(page.read_text()))
    return found


def retained_details(content_root, profile):
    """(kept, dropped) detail page files, by the rule the build itself applies.

    Links are followed transitively: a retained detail page's own front matter and Markdown can
    reach further detail pages, and those are kept too. scripts/claims.py reads this too, so what
    gets scanned for unconfirmed claims is exactly what gets rendered."""
    root = Path(content_root)
    linked = internal_links(profile)
    details = {}
    for section in ('services', 'work'):
        directory = root / section
        if not directory.is_dir():
            continue
        for page in directory.glob('*.md'):
            if page.name != '_index.md':
                details[f'/{section}/{page.stem}/'] = page
    # Fixed point: keeping a page can pull in whatever that page links to.
    keep, frontier = set(), linked & set(details)
    while frontier:
        keep |= frontier
        reached = set()
        for url in frontier:
            reached |= internal_links(details[url].read_text())
        frontier = (reached & set(details)) - keep
    return (
        [page for url, page in details.items() if url in keep],
        [page for url, page in details.items() if url not in keep],
    )


def prune_unlinked_details(content_root, profile):
    """Remove detail pages nothing retained links to."""
    for page in retained_details(content_root, profile)[1]:
        page.unlink()


def apply_palette(destination, palette):
    """Replace the theme colors in a copy's data/site.yaml with a named palette from data/palettes.json."""
    root = Path(destination)
    palettes = read(root / 'data/palettes.json')
    if palette not in palettes:
        raise ValueError(f"Unknown palette {palette!r}. Choose one of: {', '.join(palettes)}.")
    site = root / 'data/site.yaml'
    text = site.read_text()
    block = site_block(text, 'theme')
    theme = block.group(0)
    for key, color in palettes[palette]['colors'].items():
        theme, count = re.subn(r'(?m)^([ \t]+' + key + r':).*$', lambda m: m.group(1) + ' ' + json.dumps(color), theme)
        if not count:
            raise ValueError(f'data/site.yaml theme has no {key} to replace.')
    site.write_text(text[: block.start()] + theme + text[block.end() :])


FONT_KEYS = (
    'family',
    'file',
    'weights',
    'fallback',
    'heading_family',
    'heading_file',
    'heading_weights',
    'heading_fallback',
    'tracking',
)


def font_settings(root):
    """The flat font block of data/site.yaml as a dict of strings."""
    block = re.search(r'(?m)^font:\n((?:[ \t]+.*\n)+)', (Path(root) / 'data/site.yaml').read_text())
    return {k: yaml_scalar(v) for k, v in re.findall(r'(?m)^[ \t]+(\w+):[ \t]*(.*)$', block.group(1))} if block else {}


def font_errors(root):
    """Fonts must be self-hosted files with a license beside them; names and values must be plain."""
    font = font_settings(root)
    errors = []
    for prefix in ('', 'heading_'):
        family, file = font.get(prefix + 'family', ''), font.get(prefix + 'file', '')
        if prefix and not (family or file):
            continue
        label = f'data/site.yaml font.{prefix}'
        if not re.fullmatch(r'[A-Za-z0-9 ]{1,60}', family):
            errors.append(f'{label}family must be a plain font name')
        path = Path(root) / 'static' / file
        if not re.fullmatch(r'fonts/[a-z0-9-]+\.woff2', file) or not path.is_file():
            errors.append(f'{label}file must be an existing static/fonts/*.woff2 file')
            continue
        stem = path.name.replace('-latin-variable.woff2', '')
        if not (path.parent / f'OFL-{stem}.txt').is_file():
            errors.append(f'{label}file {file} has no license file (static/fonts/OFL-{stem}.txt)')
        weights = font.get(prefix + 'weights') or font.get('weights', '100 900')
        if not re.fullmatch(r'\d{3,4}( \d{3,4})?', weights):
            errors.append(f'{label}weights must look like "100 900"')
        if (font.get(prefix + 'fallback') or 'sans-serif') not in ('serif', 'sans-serif'):
            errors.append(f'{label}fallback must be serif or sans-serif')
    if not re.fullmatch(r'-?\.?\d*\.?\d+em', font.get('tracking', '-.045em')):
        errors.append('data/site.yaml font.tracking must be an em value such as -.02em')
    return errors


def apply_fonts(destination, pairing):
    """Set a copy's fonts from data/fonts.json and drop the font files (and licenses) it no longer uses."""
    root = Path(destination)
    pairings = read(root / 'data/fonts.json')
    if pairing not in pairings:
        raise ValueError(f"Unknown font pairing {pairing!r}. Choose one of: {', '.join(pairings)}.")
    chosen = pairings[pairing]
    body = chosen['body']
    heading = chosen.get('heading') or {}
    values = dict(
        family=body['family'],
        file=body['file'],
        weights=body['weights'],
        fallback=body['fallback'],
        heading_family=heading.get('family', ''),
        heading_file=heading.get('file', ''),
        heading_weights=heading.get('weights', ''),
        heading_fallback=heading.get('fallback', ''),
        tracking=chosen['tracking'],
    )
    site = root / 'data/site.yaml'
    text = site.read_text()
    block = site_block(text, 'font')
    site.write_text(
        text[: block.start()] + 'font:\n' + ''.join(f'  {k}: {json.dumps(values[k])}\n' for k in FONT_KEYS) + text[block.end() :]
    )
    used = {Path(values['file']).name, Path(values['heading_file']).name}
    for font in (root / 'static/fonts').glob('*.woff2'):
        if font.name not in used:
            font.unlink()
            stem = font.name.replace('-latin-variable.woff2', '')
            (root / 'static/fonts' / f'OFL-{stem}.txt').unlink(missing_ok=True)


# schema.org types for search engines; a compiled preset with its own name stays a plain Organization.
ORGANIZATION_TYPES = {
    'agency': 'ProfessionalService', 'consultant': 'ProfessionalService', 'clinic': 'MedicalClinic',
    'restaurant': 'Restaurant', 'nonprofit': 'NGO', 'local-service': 'LocalBusiness',
    'contractor': 'HomeAndConstructionBusiness', 'construction': 'GeneralContractor',  # "contractor" serves any trade
}


def apply_preset(destination, slug, name):
    """Select pages and remove workshop and unrelated example content in a new copy."""
    import shutil

    root = Path(destination)
    source = root / 'data/presets' / f'{slug}.json'
    profile = read(source)
    original_name = profile['name']

    def rename(value):
        if isinstance(value, str):
            return value.replace(original_name, name)
        if isinstance(value, list):
            return [rename(item) for item in value]
        if isinstance(value, dict):
            return {key: rename(item) for key, item in value.items()}
        return value

    profile = rename(profile)
    profile['name'] = name
    # Approvals belong to the business that confirmed them; a copy starts with none.
    profile.pop('approved_claims', None)
    profile.pop('claim_evidence', None)
    for preset in (root / 'data/presets').glob('*.json'):
        if preset != source:
            preset.unlink()
    selected = {s['content'] for page in profile['pages'].values() for s in page['sections']}
    profile['sections'] = {k: v for k, v in profile['sections'].items() if k in selected}
    source.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + '\n')
    (root / 'data/factory.json').write_text(json.dumps(dict(preset=slug, workshop=False), indent=2) + '\n')
    (root / 'data/examples.json').unlink(missing_ok=True)
    for path in (root / 'content').iterdir():
        if path.is_dir() and path.name not in profile['pages']:
            shutil.rmtree(path)
    for key, page in profile['pages'].items():
        file, text = page_file(key, page, name)
        path = root / 'content' / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    prune_unlinked_details(root / 'content', profile)
    # Structured contact choices follow the selected business instead of the agency demo.
    # Project types come from the preset's services section at render time; budgets and any
    # contact_form wording (labels, heading, button) are written here.
    form = dict(budgets=['To be discussed', 'I have a scope in mind'], budget_help='No sample budget is a quote.')
    (root / 'data/contact.yaml').write_text(
        json.dumps({**form, **profile.get('contact_form', {})}, indent=2, ensure_ascii=False) + '\n'
    )
    site = root / 'data/site.yaml'
    text = site.read_text()
    navigation = [
        dict(label=p['title'], url='/' if k == 'home' else '/' + k + '/') for k, p in profile['pages'].items()
        if k != 'privacy'  # the footer links it
    ]
    if len(navigation) == 1:  # a one-page site: its own named sections are the menu
        navigation += [
            dict(label=profile['sections'][s['content']]['title'], url='/#' + s['anchor'])
            for s in profile['pages']['home']['sections'] if s.get('anchor')
        ]
    text = replace_block(text, 'navigation', navigation)
    values = dict(
        notice='Preview · Content awaiting review',
        description=(profile.get('description') or '').strip()
        or f'{name}: sample business website. Content awaits review.',
        tagline=profile['label'],
        address='Example business · Details awaiting confirmation',
        email='hello@example.invalid',
        phone='',
        hours='Hours to be confirmed',
        location='Service location to be confirmed',
    )
    for key, value in values.items():
        text = replace_block(text, key, value)
    # Remove agency-specific footer/legacy copy from the client source.
    text = replace_block(text, 'cta', dict(label='Your next step', heading='Let’s talk about what you need.'))
    # The master's search-engine business details (type, city) belong to the master's business.
    text = replace_block(text, 'organization', dict(type=ORGANIZATION_TYPES.get(slug, 'Organization')))
    text = replace_block(text, 'social', dict(heading=name, caption='Fictional preview · Content awaiting review'))
    # No template renders these two, and their sample wording would block a release for nothing.
    text = re.sub(r'^work_notice:.*\n|^plans:\n(?:[ \t]+.*\n)*', '', text, flags=re.M)
    # Only a project page (layouts/work/single.html) shows this one. A copy that kept sample
    # projects keeps the notice, and the release gate refuses it until someone rewrites it.
    if not any(p.name != '_index.md' for p in (root / 'content/work').glob('*.md')):
        text = re.sub(r'^case_notice:.*\n', '', text, flags=re.M)
    accent = read(root / 'data/tones.json')[profile['tone']]
    text, count = re.subn(r'^  accent:.*$', '  accent: ' + json.dumps(accent), text, flags=re.M)
    if count != 1:
        raise ValueError(f'data/site.yaml needs exactly one theme accent and has {count}.')
    primary = next(
        (
            profile['sections'][s['content']].get('action')
            for s in profile['pages']['home']['sections']
            if profile['sections'][s['content']].get('action')
        ),
        None,
    )
    if primary:
        text = replace_block(text, 'primary_cta', primary)
    elif 'estimate' in profile['pages']:
        text = replace_block(text, 'primary_cta', dict(label='Build a project brief', url='/estimate/'))
    else:
        text = replace_block(text, 'primary_cta', dict(label='Explore', url='/'))
    site.write_text(text)
    # Asset references live in the preset *and* in the detail pages that survived pruning, whose
    # front matter names its own artwork. Scanning only the preset deleted images that a retained
    # page still rendered, which failed the build instead of the validation.
    referenced_images = referenced_assets(profile, root / 'content')
    for stem in ('fieldwork', 'forma', 'common-ground', 'northline'):
        if f'images/{stem}.png' not in referenced_images:
            (root / 'assets/images' / f'{stem}.png').unlink(missing_ok=True)
    construction_images = root / 'assets/images/construction'
    if construction_images.is_dir():
        for image in construction_images.rglob('*'):
            if image.is_file() and image.relative_to(root / 'assets').as_posix() not in referenced_images:
                image.unlink()
        if not any(construction_images.rglob('*')):
            shutil.rmtree(construction_images, ignore_errors=True)


if __name__ == '__main__':
    import sys

    errors = validate()
    if '--json' in sys.argv[1:]:
        from report import emit

        sys.exit(emit(errors))
    if errors:
        print('\n'.join(errors), file=sys.stderr)
    else:
        print('Factory configuration passed: content, variants, dependencies, page links, and assets.')
    sys.exit(bool(errors))
