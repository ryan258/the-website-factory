#!/usr/bin/env python3
"""Generate JSON Schemas, and the page that lists every choice, from data/.

  python3 scripts/schemas.py          # write schemas/*.schema.json and docs/reference/modules.md
  python3 scripts/schemas.py --check  # fail if the committed files are out of date

schemas/preset.schema.json  - data/presets/<slug>.json (editors, agents, and LLM output)
schemas/plan.schema.json    - an AI-drafted page plan (scripts/draft_plan.py structured output)
docs/reference/modules.md   - modules, presets, palettes and fonts for a person choosing one (master only)

The schemas describe shape. Cross-references (a section's content key, links to omitted
pages, image files) stay with scripts/factory.py, which remains the authority.
Also provides validate(instance, schema): a small checker for the keywords used here, so
tests and the MCP server need no third-party package.
"""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
# Where these files live: the public repository, so an $id resolves without any deployment.
# ponytail: tracks main. Pin a release tag here once the schemas need a stable version.
BASE = 'https://raw.githubusercontent.com/ryan258/the-website-factory/main/schemas/'
OUT = ROOT / 'schemas'
REFERENCE = ROOT / 'docs/reference'
# Classifying scope as included/excluded or fit/not-fit is a business decision, so an AI
# draft may not choose these modules; a person adds them in the planner.
HUMAN_ONLY = {'fit', 'inclusions', 'project-brief'}
CONTACT_FORM_TEXT = ('heading', 'company_label', 'company_help', 'type_label', 'type_placeholder', 'type_help',
                     'budget_label', 'budget_placeholder', 'budget_help', 'message_label', 'message_help', 'submit',
                     'preview_notice', 'disabled_note')

def load():
    return json.loads((ROOT/'data/modules.json').read_text()), json.loads((ROOT/'data/tones.json').read_text())

def preset_schema(registry, tones, palettes, font_pairings):
    text = {'$ref': '#/$defs/text'}
    action = {'$ref': '#/$defs/action'}
    shared = {'text': {'type': 'string', 'minLength': 1},
              'action': {'type': 'object', 'required': ['label', 'url'],
                         'properties': {'label': text, 'url': {'$ref': '#/$defs/link'}}},
              'link': {'type': 'string', 'pattern': '^(/|https://|mailto:|tel:)',
                       'description': 'A local path, credential-free HTTPS destination, mailto:, or tel: link'}}
    # Every field a template prints is declared in data/modules.json (required, optional,
    # item_required, item_optional). An optional one may be blank: the templates then leave it out.
    # The objects stay open, because a client copy may teach its own templates another field.
    blank = {'type': 'string'}
    kinds = {'action': action, 'secondary': action, 'url': {'$ref': '#/$defs/link'},
             'bullets': {'type': 'array', 'items': blank}, 'services': {'type': 'array', 'minItems': 1, 'items': text}}
    def fields(needed, optional):
        return {f: kinds.get(f, text if f in needed else blank) for f in [*needed, *optional] if f != 'items'}
    content = {}
    for key, module in registry.items():
        props = fields(module['required'], module.get('optional', []))
        if 'items' in module['required']:
            needed = ['title', 'text', *module.get('item_required', [])]
            entry = {'type': 'object', 'required': needed, 'properties': fields(needed, module.get('item_optional', []))}
            for field, choices in module.get('item_choices', {}).items():
                entry['properties'][field] = {'enum': choices}
            props['items'] = {'type': 'array', 'minItems': 1, 'items': entry}
        content[f'content-{key}'] = {'type': 'object', 'description': f"{module['name']}: {module['purpose']}",
                                     'required': module['required'], 'properties': props}
    section = {
        'type': 'object', 'required': ['module', 'variant', 'content'], 'additionalProperties': False,
        'properties': {'module': {'type': 'string', 'enum': list(registry)}, 'variant': {'type': 'string'},
                       'content': {'type': 'string', 'description': 'Key in this preset\'s "sections" object'},
                       'anchor': {'type': 'string', 'pattern': '^[a-z][a-z0-9-]*$',
                                  'description': 'Stable id for this section, so links can use /page/#anchor'}},
        'allOf': [{'if': {'properties': {'module': {'const': key}}},
                   'then': {'properties': {'variant': {'enum': module['variants']}}}} for key, module in registry.items()],
    }
    page = {'type': 'object', 'required': ['title', 'description', 'sections'],
            'properties': {'title': text, 'description': text,
                           'seo_title': {**text, 'description': 'Search-result title, shown as "<seo_title> — <business name>". '
                                                                'Without one, a home page titled "Home" is shown as the business name alone.'},
                           'sections': {'type': 'array', 'minItems': 1, 'items': section}}}
    return {
        '$schema': 'https://json-schema.org/draft/2020-12/schema',
        '$id': BASE + 'preset.schema.json',
        'title': 'Website factory preset',
        'description': 'Generated by scripts/schemas.py from data/modules.json. Run scripts/factory.py for full validation.',
        'type': 'object',
        'required': ['name', 'label', 'tone', 'pages', 'sections'],
        'properties': {
            'name': text, 'label': text, 'description': {'type': 'string'},
            'tone': {'type': 'string', 'enum': list(tones)},
            'palette': {'type': 'string', 'enum': list(palettes)},
            'font_pairing': {'type': 'string', 'enum': list(font_pairings)},
            'site_type': {'enum': ['business', 'creator']},
            'contact_mode': {'enum': ['inquiry', 'email', 'link', 'off']},
            'pages': {'type': 'object', 'required': ['home'],
                      'patternProperties': {'^[a-z][a-z0-9-]*$': page}, 'additionalProperties': False},
            'sections': {'type': 'object', 'additionalProperties': {'type': 'object'}},
            'contact_form': {'type': 'object', 'additionalProperties': False,
                             'description': 'Enquiry form wording, written to data/contact.yaml in a client copy. '
                                            'Omitted keys keep the default wording; field names stay fixed.',
                             'properties': {**{key: text for key in CONTACT_FORM_TEXT},
                                            'budgets': {'type': 'array', 'items': text,
                                                        'description': 'Budget choices. An empty list leaves the question out.'}}},
            'strings': {'type': 'object', 'additionalProperties': False,
                        'description': 'Fixed wording the section templates print (table headings, link text, form labels). '
                                       'Omitted keys keep the default in data/strings.json; "%s" stands for the item title.',
                        # Wording around an item title keeps exactly one %s, or Hugo prints a formatting error.
                        'properties': {key: {'type': 'string', 'pattern': '^[^%]*%s[^%]*$'} if '%s' in value else text
                                       for key, value in json.loads((ROOT / 'data/strings.json').read_text()).items()}},
            'approved_claims': {'type': 'array', 'items': text,
                                'description': 'Claims the business has confirmed; see scripts/claims.py'},
        },
        '$defs': {**shared, **content},
        'allOf': [{'if': {'properties': {'site_type': {'const': 'business'}, 'contact_mode': {'const': 'inquiry'}}},
                   'then': {'properties': {'pages': {'required': ['contact']}}}}],
    }

def plan_schema(registry):
    """Structured-output schema for an AI draft. Every object is closed and every field
    required (empty strings allowed), as structured outputs expect."""
    s = {'type': 'string'}
    strings = {'type': 'array', 'items': s}
    def closed(props):
        return {'type': 'object', 'properties': props, 'required': list(props), 'additionalProperties': False}
    # '' means "not chosen": the compiler then keeps its default, as it does for a plan without the field.
    def choice(name):
        return {'enum': ['', *json.loads((ROOT / 'data' / name).read_text())]}
    # One paragraph used to fill a section's intro and its items at once. Each now has its own
    # field. value/when/place are the item fields some modules require (a price, a date, a place).
    item = closed({'title': s, 'text': s, 'value': s, 'when': s, 'place': s})
    section = closed({'kind': {'enum': [k for k in registry if k not in HUMAN_ONLY]},
                      'variant': s, 'title': s, 'intro': s, 'body': s, 'items': {'type': 'array', 'items': item},
                      'notice': s, 'cta': s})
    # purpose is a planning note. description and seo_title are what a visitor sees in search results.
    page = closed({'name': s, 'purpose': s, 'description': s, 'seo_title': s, 'action': s,
                   'sections': {'type': 'array', 'items': section}})
    return {
        '$schema': 'https://json-schema.org/draft/2020-12/schema',
        '$id': BASE + 'plan.schema.json',
        'title': 'AI-drafted website plan',
        'description': 'Generated by scripts/schemas.py. Output shape for scripts/draft_plan.py.',
        **closed({'name': s, 'business': s, 'audience': s, 'goal': s, 'description': s,
                  'tone': choice('tones.json'), 'palette': choice('palettes.json'),
                  'font_pairing': choice('fonts.json'), 'facts': strings,
                  'unknowns': strings, 'pages': {'type': 'array', 'items': page}}),
    }

def generated():
    registry, tones = load()
    palettes = json.loads((ROOT/'data/palettes.json').read_text())
    font_pairings = json.loads((ROOT/'data/fonts.json').read_text())
    return {'preset.schema.json': preset_schema(registry, tones, palettes, font_pairings), 'plan.schema.json': plan_schema(registry)}

def validate(instance, schema, root=None, path='$'):
    """Return a list of 'path: problem' strings for the JSON Schema keywords these files use."""
    root = root or schema
    if '$ref' in schema:
        target = root
        for part in schema['$ref'].lstrip('#/').split('/'):
            target = target[part]
        return validate(instance, target, root, path)
    errors = []
    kind = schema.get('type')
    types = {'object': dict, 'array': list, 'string': str, 'boolean': bool}
    kinds = kind if isinstance(kind, list) else [kind]
    if all(k in types for k in kinds) and not isinstance(instance, tuple(types[k] for k in kinds)):
        return [f'{path}: expected {" or ".join(kinds)}']
    if 'const' in schema and instance != schema['const']:
        errors.append(f'{path}: must be {schema["const"]!r}')
    if 'enum' in schema and instance not in schema['enum']:
        errors.append(f'{path}: {instance!r} is not one of {schema["enum"]}')
    if isinstance(instance, str):
        if len(instance) < schema.get('minLength', 0):
            errors.append(f'{path}: must not be empty')
        if 'pattern' in schema and not re.search(schema['pattern'], instance):
            errors.append(f'{path}: does not match {schema["pattern"]}')
    if isinstance(instance, list):
        if len(instance) < schema.get('minItems', 0):
            errors.append(f'{path}: needs at least {schema["minItems"]} item(s)')
        if 'items' in schema:
            for i, value in enumerate(instance):
                errors += validate(value, schema['items'], root, f'{path}[{i}]')
    if isinstance(instance, dict):
        for field in schema.get('required', []):
            if field not in instance:
                errors.append(f'{path}: missing {field}')
        props, patterns = schema.get('properties', {}), schema.get('patternProperties', {})
        for key, value in instance.items():
            matched = False
            if key in props:
                matched = True
                errors += validate(value, props[key], root, f'{path}.{key}')
            for pattern, sub in patterns.items():
                if re.search(pattern, key):
                    matched = True
                    errors += validate(value, sub, root, f'{path}.{key}')
            extra = schema.get('additionalProperties', True)
            if not matched and extra is False:
                errors.append(f'{path}: unexpected field {key}')
            elif not matched and isinstance(extra, dict):
                errors += validate(value, extra, root, f'{path}.{key}')
    for sub in schema.get('allOf', []):
        if 'if' in sub:
            if not validate(instance, sub['if'], root, path):
                errors += validate(instance, sub.get('then', {}), root, path)
        else:
            errors += validate(instance, sub, root, path)
    return errors

def module_page(registry):
    """Every choice in one page, written from the data, so no guide has to list them by hand."""
    def table(head, rows):
        return '\n'.join('| ' + ' | '.join(cells) + ' |' for cells in [head, ['---'] * len(head), *rows])
    def code(names):
        return ', '.join(f'`{name}`' for name in names)
    def item_fields(module):
        choices = module.get('item_choices', {})
        return ', '.join(f'`{field}`' + (f' ({" or ".join(choices[field])})' if field in choices else '')
                         for field in module.get('item_required', []))
    presets = {path.stem: json.loads(path.read_text()) for path in sorted((ROOT / 'data/presets').glob('*.json'))}
    looks = {name: json.loads((ROOT / 'data' / f'{name}.json').read_text()) for name in ('palettes', 'fonts')}
    return f"""# What you can choose from

Written by `python3 scripts/schemas.py` from the files in `data/`. Edit those, not this page: CI fails when it is out of date.

{len(registry)} modules in {sum(len(module['variants']) for module in registry.values())} layouts, {len(presets)} presets, \
{len(looks['palettes'])} palettes and {len(looks['fonts'])} font pairings. To see every layout drawn, run
`./wf open --workshop` and open `/site-kit/catalog/`.

## Modules

A section names a module, one of its layouts, and the key that holds its copy. Every item needs a `title` and `text`.
Optional fields are listed in `data/modules.json`.

{table(['Module', 'What it does', 'Layouts', 'Needs', 'Each item also needs'],
       [[f'`{key}` {module["name"]}', module['purpose'], code(module['variants']),
         code(module['required']) + ''.join(f', and a `{page}` page' for page in module['dependencies']), item_fields(module)]
        for key, module in registry.items()])}

## Presets

Each one is a whole site to cut down. `./wf new` offers them.

{table(['Preset', 'For', 'Pages', 'Home page, in order'],
       [[f'`{slug}` {preset["name"]}', preset.get('site_type', 'business'), code(preset['pages']),
         ' → '.join(f'{section["module"]}/{section["variant"]}' for section in preset['pages']['home']['sections'])]
        for slug, preset in presets.items()])}

## Palettes

`--palette NAME` when you make a copy. `scripts/contrast.py` checks every one in light and dark.

{table(['Palette', 'Good for'], [[f'`{name}`', palette['use']] for name, palette in looks['palettes'].items()])}

## Font pairings

`--fonts NAME` when you make a copy. All are served from the site itself.

{table(['Pairing', 'Good for'], [[f'`{name}`', pairing['use']] for name, pairing in looks['fonts'].items()])}
"""

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    files = {OUT / name: json.dumps(schema, indent=2) + '\n' for name, schema in generated().items()}
    if REFERENCE.is_dir():  # a client copy has no docs/reference
        files[REFERENCE / 'modules.md'] = module_page(load()[0])
    stale = []
    for target, text in files.items():
        if '--check' in argv:
            if not target.is_file() or target.read_text() != text:
                stale.append(target.name)
        else:
            target.parent.mkdir(exist_ok=True)
            target.write_text(text)
    if stale:
        print(f'Out of date: {", ".join(stale)}. Run python3 scripts/schemas.py.', file=sys.stderr)
        return 1
    print('Schemas are up to date.' if '--check' in argv else f'Wrote {", ".join(target.name for target in files)}.')
    return 0

if __name__ == '__main__':
    sys.exit(main())
