#!/usr/bin/env python3
"""The website factory as an MCP server (stdio, JSON-RPC 2.0, standard library only).

Claude Code picks it up from .mcp.json in the project root. Any MCP client can run:

  python3 scripts/mcp_server.py

Tools read the master and its generated output. Five have side effects, and say so:
build_site writes public/ (generated output only), create_client_site writes a new folder
outside the master, set_facts rewrites data/site.yaml and the contact page's email, phone
and hours, stage_site publishes a noindex, form-off copy to
https://<client-name>.258webco.com/, and draft_plan makes a paid Claude API call.

stage_site and draft_plan are off until a person starts the server with WF_ALLOW="stage draft"
(or just one of the two words) in its environment.

build_site, check_site, set_facts, status, and stage_site take an optional site folder, so one
session can drive a client copy. They run the scripts in that folder, so it must be a copy this
factory made. Nothing commits, pushes, deploys a live site, or enables a contact form.
"""
import contextlib
import io
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import claims  # noqa: E402
import factory  # noqa: E402
import from_plan  # noqa: E402
import report  # noqa: E402
import schemas  # noqa: E402

PROTOCOL_VERSIONS = ('2025-06-18', '2025-03-26', '2024-11-05')

def registry():
    return json.loads((ROOT / 'data/modules.json').read_text())

def preset_file(slug):
    path = ROOT / 'data/presets' / f'{slug}.json'
    if not slug or '/' in slug or not path.is_file():
        raise ValueError(f'No preset named {slug!r}. Use list_presets.')
    return json.loads(path.read_text())

def site_root(site=None):
    """The master, or a client copy this factory made. The tools run the scripts they find there, so any other folder is refused."""
    if not site:
        return ROOT
    import hmac
    import new_site
    root = Path(site).expanduser().resolve()
    try:
        ours = hmac.compare_digest(json.loads((root / 'scripts/scaffold-origin.json').read_text())['seal'], new_site.seal(root))
    except (OSError, ValueError, LookupError, TypeError):
        ours = False
    if not ours:
        raise ValueError(f'{site} is not a copy this factory made in that place, so nothing in it was run. For an older or moved '
                         f'copy, a person can run ./wf upgrade {site} --write in the factory once, or work from inside that folder.')
    return root

def run_script(*args, root=ROOT):
    import build
    # A client copy has no pinned tools of its own; build.environment() lends it the master's Hugo and Sass.
    result = subprocess.run([sys.executable, str(root / 'scripts' / args[0]), *args[1:]], cwd=root,
                            env=build.environment(), capture_output=True, text=True)
    try:
        return json.loads(result.stdout)
    except ValueError:
        return {'ok': False, 'errors': [{'code': 'ERROR', 'message': (result.stderr or result.stdout).strip()[-2000:]}]}

# --- tools -----------------------------------------------------------------------------

def list_modules():
    return {key: {'name': m['name'], 'purpose': m['purpose'], 'variants': m['variants'], 'required': m['required'],
                  'optional': m.get('optional', []), 'item_required': m.get('item_required', []),
                  'item_optional': m.get('item_optional', []), 'item_choices': m.get('item_choices', {}),
                  'dependencies': m.get('dependencies', [])} for key, m in registry().items()}

def list_presets():
    selected = json.loads((ROOT / 'data/factory.json').read_text())['preset']
    return [{'slug': p.stem, 'name': d['name'], 'tone': d.get('tone'), 'pages': list(d['pages']), 'selected': p.stem == selected}
            for p in sorted((ROOT / 'data/presets').glob('*.json')) for d in [json.loads(p.read_text())]]

def get_preset(slug):
    return preset_file(slug)

def get_schema(name):
    if name not in ('preset', 'plan'):
        raise ValueError('name must be "preset" or "plan".')
    return schemas.generated()[f'{name}.schema.json']

def validate_preset(preset, slug='candidate'):
    """Schema shape plus the full factory rules, without writing anything.

    Type errors stop before semantic traversal, so malformed nested fields cannot
    crash the stdio session. Other schema errors retain the factory's specific
    diagnostic codes, field pointers, and repair hints alongside schema details."""
    # Errors are filtered by the slug prefix below, so a bad slug's own error would be dropped.
    if not isinstance(slug, str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]*', slug):
        return report.result([f'Invalid preset identifier {slug!r}: use lowercase letters, digits, and hyphens.'])
    shape = schemas.validate(preset, schemas.generated()['preset.schema.json'])
    if any(': expected ' in problem for problem in shape):
        return report.result(shape)
    rules = factory.validate(ROOT, extra_presets={slug: preset})
    return report.result(shape + [e for e in rules if e.startswith((f'{slug}:', f'{slug}/'))])

def check_claims(slug=None, preset=None):
    data = preset if preset is not None else preset_file(slug or json.loads((ROOT / 'data/factory.json').read_text())['preset'])
    found = claims.find(data, root=ROOT if preset is None else None)
    return {'ok': all(f['approved'] for f in found), 'scope': 'preset-only' if preset is not None else 'site',
            'findings': found, 'limitation': 'Pattern checks identify review candidates; they do not establish factual truth.'}

def compile_plan(plan, name=None):
    changes = []
    slug, preset = from_plan.convert_plan_to_preset(plan, registry(), changes)
    if name and name.strip():
        # The business name sets both the address-safe slug and the name the site shows.
        slug, preset = from_plan.slugify(name), {**preset, 'name': name.strip()}
    result = validate_preset(preset, slug)
    return {**result, 'slug': slug, 'preset': preset, 'changes': changes}

def build_site(workshop=False, site=None):
    return run_script('build.py', '--json', *(['--workshop'] if workshop else []), root=site_root(site))

def check_site(workshop=False, site=None):
    root = site_root(site)
    return run_script('check_site.py', str(root / ('public-workshop' if workshop else 'public')), '--json', root=root)

def set_facts(facts, site=None):
    import wf
    return report.result(wf.write_facts(site_root(site), facts))

def status(site=None):
    return run_script('wf.py', 'status', '--json', root=site_root(site))

def stage_site(site=None, draft=False):
    import stage
    return stage.stage(site_root(site), draft)

def create_client_site(destination, name, preset=None, plan=None):
    import factory_run
    import new_site
    if bool(preset) == bool(plan):
        raise ValueError('Give exactly one of preset (a slug or a preset object) or plan (a planner export).')
    if plan:
        dest, code = factory_run.run(plan, destination, name, 'mcp plan')
        return {'ok': code == 0, 'created': True, 'validated': True, 'built': code == 0, 'checked': code == 0,
                'destination': str(dest), 'review': (dest / 'docs/plan-review.md').read_text()}
    if isinstance(preset, dict):
        # A hand-written preset keeps every item; a plan carries one body per section.
        slug, preset = from_plan.slugify(name), {**preset, 'name': name.strip()}
        checked = validate_preset(preset, slug)
        if not checked['ok']:
            return {**checked, 'created': False}
        dest = new_site.create(destination, name, slug, profile=preset)
    else:
        dest = new_site.create(destination, name, preset)
    import build
    result = subprocess.run([sys.executable, str(dest / 'scripts/build.py'), '--json'],
                            cwd=dest, env=build.environment(), capture_output=True, text=True)
    return {'ok': result.returncode == 0, 'created': True, 'validated': True,
            'built': result.returncode == 0, 'checked': result.returncode == 0,
            'destination': str(dest), 'build_result': (result.stdout or result.stderr).strip()}

def draft_plan(brief):
    import draft_plan as drafting
    return drafting.draft(brief, source='mcp brief')

# These two act outside this computer, one in public and one for money, so a person switches each on where the
# server starts: WF_ALLOW="stage draft".
SWITCHES = {'stage_site': 'stage', 'draft_plan': 'draft'}

TEXT, OBJECT, BOOL = {'type': 'string'}, {'type': 'object'}, {'type': 'boolean'}
SITE = {'type': 'string', 'description': 'A client copy this factory made; omit for this project.'}
FACTS = {'type': 'object', 'additionalProperties': False,
         'properties': {key: TEXT for key in (
             'tagline', 'description', 'address', 'email', 'phone', 'hours', 'location', 'notice', 'caption',
             'street', 'locality', 'region', 'postcode', 'country', 'opening_hours', 'profiles')}}
def schema(required=(), **props):
    return {'type': 'object', 'properties': props, 'required': list(required), 'additionalProperties': False}

TOOLS = {
    'list_modules': (list_modules, 'List all section modules: purpose, variants, required and optional content, and dependencies.', schema()),
    'list_presets': (list_presets, 'List available business and creator presets; marks the selected one in this project.', schema()),
    'get_preset': (get_preset, 'Read one preset (pages, sections, copy) by slug.', schema(['slug'], slug=TEXT)),
    'get_schema': (get_schema, 'Get the JSON Schema for a "preset" or an AI-drafted "plan".', schema(['name'], name={'enum': ['preset', 'plan']})),
    'validate_preset': (validate_preset, 'Validate a preset object against the schema and every factory rule. Writes nothing.',
                        schema(['preset'], preset=OBJECT, slug=TEXT)),
    'check_claims': (check_claims, 'Find prices, counts, ratings, testimonials, and absolute words that need the business to confirm them. '
                     'Pass a preset slug, or a preset object.', schema([], slug=TEXT, preset=OBJECT)),
    'compile_plan': (compile_plan, 'Compile a planner export into a preset and validate it. Writes nothing. "changes" lists what the '
                     'compiler added or altered on its own.',
                     schema(['plan'], plan=OBJECT, name=TEXT)),
    'build_site': (build_site, 'Build and check this project or a client copy. Side effect: rewrites generated output in '
                   'public/ (or public-workshop/).', schema([], workshop=BOOL, site=SITE)),
    'check_site': (check_site, 'Check the last build: links, metadata, headings, robots, and size budgets.',
                   schema([], workshop=BOOL, site=SITE)),
    'set_facts': (set_facts, 'Set business details in data/site.yaml: tagline, description, address, email, phone, hours, location, '
                  'notice, caption (link-preview image), and for search engines street, locality, region, postcode, country, '
                  'opening_hours (Mo-Fr 08:00-17:00, Sa 09:00-12:00) and profiles (https links, spaces between). Only facts the business confirmed; never invent them. "" clears one. '
                  'Side effect: rewrites data/site.yaml, and the Email, Phone and Hours items on the contact page; build_site afterwards.', schema(['facts'], facts=FACTS, site=SITE)),
    'status': (status, 'What is left before handover: build freshness, open claims, "To be confirmed" placeholders, content '
               'changed since owner review, and the next step.', schema([], site=SITE)),
    'stage_site': (stage_site, 'Publish this project or a client copy to development staging at '
                   'https://<client-name>.258webco.com/, the link the client reviews: noindex, contact form off, static files '
                   'only. Side effect: deploys a Cloudflare Worker and its DNS record; anyone with the link can view it. '
                   'Content the owner has not approved is staged with a "Draft for review" line on every page. A site '
                   'with unconfirmed claims is refused unless draft is true; set it only when the user asked for a draft '
                   'link. Use only when the user asked to stage. Off unless a person started this server with WF_ALLOW=stage.',
                   schema([], site=SITE, draft={'type': 'boolean', 'description': 'Stage although claims are unconfirmed.'})),
    'create_client_site': (create_client_site, 'Create a separate client copy outside the master from a preset slug, a preset '
                           'object (validated first; keeps every item), or a planner export, then build it. Side effect: writes '
                           'the destination folder (which must not exist).',
                           schema(['destination', 'name'], destination=TEXT, name=TEXT, preset={'type': ['string', 'object']},
                                  plan=OBJECT)),
    'draft_plan': (draft_plan, 'Draft a planner export from a client brief with Claude. Side effect: a paid API call, and one more if '
                   'the first draft cannot be built; needs '
                   'ANTHROPIC_API_KEY. The draft marks unknown facts "To be confirmed" and needs human review. '
                   'Off unless a person started this server with WF_ALLOW=draft.',
                   schema(['brief'], brief=TEXT)),
}

# --- protocol --------------------------------------------------------------------------

def handle(message):
    """Return the JSON-RPC response for one message, or None for a notification."""
    ident = message.get('id') if isinstance(message, dict) else None
    if isinstance(ident, (dict, list, bool)):
        ident = None
    def ok(result):
        return {'jsonrpc': '2.0', 'id': ident, 'result': result}
    def error(code, text):
        return {'jsonrpc': '2.0', 'id': ident, 'error': {'code': code, 'message': text}}
    if (not isinstance(message, dict) or message.get('jsonrpc') != '2.0'
            or not isinstance(message.get('method'), str)
            or isinstance(message.get('id'), (dict, list, bool))):
        return error(-32600, 'Invalid request')
    if 'id' not in message:
        return None
    method, params = message['method'], message.get('params', {})
    if not isinstance(params, dict):
        return error(-32602, 'params must be an object')
    if method == 'initialize':
        asked = params.get('protocolVersion')
        return ok({'protocolVersion': asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
                   'capabilities': {'tools': {}},
                   'serverInfo': {'name': 'website-factory', 'version': '1.0.0'},
                   'instructions': 'Tools for the Hugo website factory. Never invent business facts: '
                                   'use "To be confirmed" and check_claims before anything is published. '
                                   'Client loop: list_modules and get_schema("preset"), write a preset, validate_preset, '
                                   'create_client_site, then set_facts, build_site, and status with site set to the copy.'})
    if method == 'ping':
        return ok({})
    if method == 'tools/list':
        return ok({'tools': [{'name': n, 'description': d, 'inputSchema': s,
                             'annotations': {'readOnlyHint': n not in ('build_site', 'create_client_site', 'set_facts', 'stage_site', 'draft_plan'),
                                             'destructiveHint': n in ('stage_site', 'set_facts', 'build_site'),
                                             'idempotentHint': n not in ('create_client_site', 'draft_plan'),
                                             'openWorldHint': n in ('draft_plan', 'stage_site')}} for n, (_, d, s) in TOOLS.items()]})
    if method == 'tools/call':
        name = params.get('name')
        if not isinstance(name, str) or name not in TOOLS:
            return error(-32602, f'Unknown tool: {name}')
        switch = SWITCHES.get(name)
        if switch and switch not in os.environ.get('WF_ALLOW', '').split():
            return ok({'content': [{'type': 'text', 'text': f'{name} is switched off, so nothing was done. The person running this '
                                    f'factory can start the server with WF_ALLOW={switch}, or run the command themselves '
                                    '(docs/operator-guide.md).'}], 'isError': True})
        function, _, input_schema = TOOLS[name]
        arguments = params.get('arguments', {})
        problems = schemas.validate(arguments, input_schema)
        if problems:
            return ok({'content': [{'type': 'text', 'text': 'Invalid arguments: ' + '; '.join(problems)}], 'isError': True})
        try:
            # Anything a tool prints must not reach stdout, which carries the protocol.
            with contextlib.redirect_stdout(io.StringIO()):
                value = function(**arguments)
        except (ValueError, FileExistsError, SystemExit) as failure:
            return ok({'content': [{'type': 'text', 'text': str(failure)}], 'isError': True})
        except Exception:
            traceback.print_exc(file=sys.stderr)
            return ok({'content': [{'type': 'text', 'text': f'{name} failed unexpectedly; see the server log.'}], 'isError': True})
        text = json.dumps(value, indent=2, ensure_ascii=False)
        result = {'content': [{'type': 'text', 'text': text}]}
        if isinstance(value, dict):
            result['structuredContent'] = value
        if isinstance(value, dict) and value.get('ok') is False:
            result['isError'] = True
        return ok(result)
    return error(-32601, f'Method not found: {method}')

def main():
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except ValueError:
            response = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error'}}
        else:
            response = handle(message) if isinstance(message, dict) else \
                {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Invalid request'}}
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + '\n')
            sys.stdout.flush()
    return 0

if __name__ == '__main__':
    sys.exit(main())
