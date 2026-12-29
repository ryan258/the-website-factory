#!/usr/bin/env python3
"""Short factory commands. Everything stays on this computer except `stage`, which publishes a review link,
and `care` and `inbox`, which only read live sites and stored enquiries. No paid calls."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def call(script, *args):
    return subprocess.call([sys.executable, str(ROOT / 'scripts' / script), *args], cwd=ROOT)


def backup(root):
    import site_state
    files = set(site_state.source_inventory(root))
    files.update(p.relative_to(root).as_posix() for p in (root / 'docs').rglob('*') if p.is_file())
    files.update(p.relative_to(root).as_posix() for p in (root / 'schemas').rglob('*') if p.is_file())
    files.update(p.relative_to(root).as_posix() for p in (root / 'evals').rglob('*') if p.is_file())
    files.update(p.relative_to(root).as_posix() for p in (root / '.github').rglob('*') if p.is_file())
    # Never a visitor's messages: an archive outlives the 90 days the privacy page promises.
    files.update(p.name for p in root.glob('*.md') if not p.name.startswith('enquiries'))
    files.update(name for name in ('wf', '.wrangler-version', 'package.json', 'package-lock.json', 'requirements-dev.txt',
                                  'requirements-vertical.txt', 'ruff.toml', '.mcp.json', '.gitignore', '.gitnexusrc', 'go.sh',
                                  'care-sites.txt', 'reports/staging.json', 'reports/packages.json')
                 if (root / name).is_file())
    files = {name for name in files if not any(part == '.env' or part.startswith('.env.') or part in
             ('.git', '.venv', 'node_modules', '__pycache__') for part in Path(name).parts)}
    target = root / 'reports/backups' / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ') + '.zip')
    target.parent.mkdir(parents=True, exist_ok=True)
    for name in files:
        path = root / name
        if path.is_symlink() or any(p.is_symlink() for p in path.parents if p != root and root in p.parents):
            raise ValueError(f'Backup refuses symlink: {name}')
    # Named .zip only once complete, so an interrupted backup can never be mistaken for a good one.
    pending = target.with_suffix('.partial')
    try:
        with zipfile.ZipFile(pending, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
            for name in sorted(files):
                archive.write(root / name, name)
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)
    return target


def restore(archive_path, destination):
    """Validate an archive completely before creating a new, exclusively owned folder."""
    destination = Path(destination).expanduser().absolute()
    with zipfile.ZipFile(archive_path) as archive:
        entries = archive.infolist()
        names = [item.filename for item in entries]
        if len(names) != len(set(names)) or sum(item.file_size for item in entries) > 1024**3:
            raise ValueError('Archive contains duplicate entries or exceeds the 1 GB source limit.')
        for item in entries:
            path = Path(item.filename)
            mode = item.external_attr >> 16
            if (path.is_absolute() or '..' in path.parts or '\\' in item.filename or re.match(r'[A-Za-z]:', item.filename)
                    or stat.S_ISLNK(mode) or item.is_dir() or not path.parts
                    or any(part in ('.git', '.env', '.venv', 'node_modules') or part.startswith('.env.') for part in path.parts)):
                raise ValueError(f'Unsafe backup entry: {item.filename}')
        destination.mkdir()
        try:
            for item in entries:
                path = destination / item.filename
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as source, path.open('xb') as target:
                    shutil.copyfileobj(source, target)
                if item.filename == 'wf':
                    path.chmod(0o755)
        except BaseException:
            shutil.rmtree(destination)
            raise
    return destination


FACTS = [('tagline', 'Tagline (one short line)'), ('description', 'One sentence for search results'),
         ('address', 'Footer address or service area'), ('email', 'Public email address'), ('phone', 'Public phone number'),
         ('hours', 'Opening hours'), ('location', 'Where the business works'),
         ('notice', 'Footer note after the name (usually blank)')]

# Details kept inside a one-line mapping in site.yaml: the link-preview image, and what search engines read.
MAPPED = {
    'caption': ('social', 'Caption on the link-preview image'),
    'street': ('organization', 'Street address for Google (blank if customers do not visit)'),
    'locality': ('organization', 'Town or city'), 'region': ('organization', 'State or region, such as AR'),
    'postcode': ('organization', 'ZIP or postcode'), 'country': ('organization', 'Country code, such as US'),
    'opening_hours': ('organization', 'Opening hours for Google, like Mo-Fr 08:00-17:00, Sa 09:00-12:00'),
    'profiles': ('organization', 'Links to the business on Google, Facebook and so on, with spaces between'),
}
DAY, TIME = '(?:Mo|Tu|We|Th|Fr|Sa|Su)', r'(?:[01]\d|2[0-3]):[0-5]\d'
OPENING = re.compile(rf'{DAY}(?:-{DAY})? {TIME}-{TIME}(?:, *{DAY}(?:-{DAY})? {TIME}-{TIME})*')

EMAIL = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')


def fact_error(key, value):
    """Why this value cannot be used, or None. A blank value is always fine: it clears the fact."""
    import factory
    if not value:
        return None
    if key == 'email' and not EMAIL.fullmatch(value):
        return f'{value!r} is not an email address.'
    if key == 'phone' and factory.contact_link_error('tel:' + value):
        return f'{value!r} is not a phone number of 7 to 15 digits.'
    if key == 'opening_hours' and not OPENING.fullmatch(value):
        return f'{value!r} is not in the form Mo-Fr 08:00-17:00, Sa 09:00-12:00.'
    if key == 'profiles' and not all(re.fullmatch(r'https://[^\s/]+\.[^\s]+', link) for link in value.split()):
        return 'Use full https:// links with spaces between them.'
    return None


def write_facts(root, values):
    """Set confirmed business details in data/site.yaml and return the factory's validation errors.

    values maps FACTS or MAPPED keys to strings; '' clears one.
    Every value is checked before anything is written, so a bad one changes nothing."""
    import factory
    path = root / 'data/site.yaml'
    text = path.read_text()
    known = [key for key, _ in FACTS] + list(MAPPED)
    for key, value in values.items():
        if key not in known:
            raise ValueError(f'Unknown fact {key!r}. Use one of: {", ".join(known)}.')
        if not isinstance(value, str):
            raise ValueError(f'{key} must be text.')
        if problem := fact_error(key, value):
            raise ValueError(problem)
    if 'phone' in values and not re.search(r'^phone:', text, re.M):  # a copy made before phones were asked for
        text = re.sub(r'^(email:.*\n)', r'\1phone: ""\n', text, count=1, flags=re.M)
    for key, value in values.items():
        if key in MAPPED:
            block = MAPPED[key][0]
            found = re.search(rf'^{block}:\s*(\{{.*\}})\s*$', text, re.M)
            if not found:  # one-line JSON mapping, as new_site.py writes it
                raise ValueError(f'data/site.yaml has no one-line {block} mapping to hold {key}.')
            mapping = {**json.loads(found.group(1)), key: value}
            if not value and block == 'organization':
                del mapping[key]
            text = text[:found.start()] + f'{block}: ' + json.dumps(mapping, ensure_ascii=False) + text[found.end():]
            continue
        match = re.search(rf'^{key}:(.*)$', text, re.M)
        if not match:
            raise ValueError(f'data/site.yaml has no {key} line.')
        text = text[:match.start()] + f'{key}: {json.dumps(value, ensure_ascii=False)}' + text[match.end():]
    if set(values) & set(factory.FACT_ITEMS):
        # The contact section's "Email", "Phone" and "Hours" items are page copy in the preset; keep
        # them in step with site.yaml so the contact page, the footer and search data never disagree.
        preset_path = root / 'data/presets' / (json.loads((root / 'data/factory.json').read_text())['preset'] + '.json')
        preset = json.loads(preset_path.read_text())
        items = []
        for key, item in factory.fact_items(preset):
            if key in values:
                item['text'] = values[key] or 'To be confirmed'
                scheme = {'email': 'mailto:', 'phone': 'tel:'}.get(key)
                if scheme and str(item.get('url', '')).startswith(scheme):  # or it would still reach the old one
                    address = values[key] if key == 'email' else re.sub(r'[^\d+]', '', values[key])
                    item['url'] = scheme + address
                    if not address:
                        del item['url']
                items.append(item)
        if items:
            pending = preset_path.with_suffix('.json.tmp')
            pending.write_text(json.dumps(preset, indent=2, ensure_ascii=False) + '\n')
            pending.replace(preset_path)
    pending = path.with_suffix('.yaml.tmp')
    pending.write_text(text)
    pending.replace(path)
    return factory.validate(root)


def facts(root, ask=input):
    """Ask for the business details in data/site.yaml, one at a time. Only confirmed facts belong here."""
    import factory
    text = (root / 'data/site.yaml').read_text()
    print('Business details for data/site.yaml. Type only confirmed facts.\nEnter keeps the current value; a single - clears it.')
    values, questions = {}, []
    for key, question in FACTS:
        match = re.search(rf'^{key}:(.*)$', text, re.M)
        if match or key == 'phone':
            questions.append((key, question, factory.yaml_scalar(match.group(1)) if match else ''))
    for key, (block, question) in MAPPED.items():
        found = re.search(rf'^{block}:\s*(\{{.*\}})\s*$', text, re.M)
        if found:
            questions.append((key, question, json.loads(found.group(1)).get(key, '')))
    for key, question, old in questions:
        for _ in range(5):
            answer = ask(f'\n{question}\n  now: {old or "(blank)"}\n  > ').strip()
            value = '' if answer == '-' else answer
            problem = fact_error(key, value)
            if not problem:
                break
            print(f'  {problem} Try again, or - to leave it blank.')
        else:
            raise ValueError(f'No usable {key} given.')
        if answer:  # Enter keeps the current value, here and in the page copy that repeats it
            values[key] = value
    errors = write_facts(root, values)
    print('\nSaved data/site.yaml.' + (' Problems:\n' + '\n'.join(errors) if errors else ' Next: ./wf status, then ./wf open.'))
    return 1 if errors else 0


COMMANDS = {
    'status': 'build freshness, open claims and placeholders, and the next step (the default)',
    'review': 'show changed content grouped by page with old -> new text since owner review',
    'questions': 'turn "To be confirmed" placeholders and missing facts into a client questionnaire',
    'launch-check': 'read-only pre-flight check before going live (claims, review, form, Turnstile, exports)',
    'cost': 'summarize recorded AI draft token usage from reports/usage.jsonl',
    'new': 'guided client copy, one lettered question at a time',
    'facts': 'business details (email, address, hours, area), one question at a time',
    'open': 'build and serve the saved source on http://127.0.0.1:1313/ (--watch rebuilds on edits)',
    'check': 'build, strict claims check, and palette contrast',
    'backup': 'source archive under reports/backups/',
    'restore': 'ARCHIVE NEW_FOLDER: unpack a backup into a new folder',
    'handover': 'build and write the handover report',
    'approve': '--by NAME [--page SLUG]: record owner review of current content (--keep-sample-text accepts neutral starter wording)',
    'preview-plan': 'PLAN_JSON NEW_FOLDER: build and serve a saved plan (no API call)',
    'eject': 'NEW_FOLDER: plain Hugo copy with no factory attached',
    'package': 'SITE_FOLDER NEW_FOLDER --domain NAME | --list: readable pages, form and Cloudflare settings for the client to own',
    'care': 'care-plan check of live sites in care-sites.txt (GET only)',
    'inbox': 'stored contact-form enquiries: how many, how old, any nobody was told about (triage, list, export, ack, delete also work)',
    'upgrade': 'CLIENT_FOLDER [--write]: send committed factory fixes to a client copy (dry run first)',
    'stage': '[SITE_FOLDER] [--draft] [--replace] | --list | --unstage NAME: publish or manage https://<client>.258webco.com/ staging links',
}


def review_diff(root, state, page_filter=None):
    """Group changed fields by page/area and show old -> new text."""
    import site_state
    preset = site_state.selected(root)
    section_to_page = {}
    for page_key, page_def in preset['pages'].items():
        for spec in page_def.get('sections', []):
            section_to_page.setdefault(spec.get('content'), page_key)
    approved_hashes = set(state.get('reviewed_fields', {}).values())
    old_texts = state.get('reviewed_texts', {})
    new_texts = state.get('field_texts', {})
    groups = {}
    for path in state['changed_fields']:
        if path.startswith('pages.'):
            group = path.split('.')[1]
        elif path.startswith('sections.'):
            sec = path.split('.')[1].split('[')[0]
            group = section_to_page.get(sec, f'section:{sec}')
        else:
            group = 'site & assets'
        if page_filter and group != page_filter:
            continue
        groups.setdefault(group, []).append(path)
    if not groups:
        return 'No changed fields' + (f' on page "{page_filter}".' if page_filter else '.')
    lines = []
    for group, paths in sorted(groups.items()):
        lines.append(f'=== {group} ({len(paths)} changed) ===')
        for path in paths:
            new_val = new_texts.get(path)
            old_val = old_texts.get(path)
            digest = state['fields'].get(path)
            if new_val is None:
                lines.append(f'  - {path}: (file or binary asset changed)')
            elif old_val is not None:
                lines.append(f'  - {path}:\n      old: {old_val[:140]}\n      new: {new_val[:140]}')
            elif digest in approved_hashes:
                lines.append(f'  - {path} (moved, same text): {new_val[:140]}')
            else:
                lines.append(f'  - {path} (new): {new_val[:140]}')
    return '\n'.join(lines)


def client_questions(root, state):
    """Build an email-ready Markdown questionnaire from open placeholders and missing site.yaml facts."""
    import factory
    import site_state
    preset = site_state.selected(root)
    site_text = (root / 'data/site.yaml').read_text() if (root / 'data/site.yaml').is_file() else ''
    lines = [f'# Client Questions — {preset["name"]}', '',
             'Please reply with confirmed details for the items below. Leave anything blank if you prefer not to publish it.', '']
    fact_qs = []
    for key, label in FACTS:
        match = re.search(rf'^{key}:(.*)$', site_text, re.M)
        val = factory.yaml_scalar(match.group(1)) if match else ''
        if not val or 'example.invalid' in val.lower() or 'to be confirmed' in val.lower() or 'awaiting' in val.lower():
            fact_qs.append(f'- **{label}** (`{key}`):')
    if fact_qs:
        lines += ['## Business details', ''] + fact_qs + ['']
    tbc = [p for p in state['placeholders'] if p not in state['samples'] and not p.startswith('data/site.yaml')]
    if tbc:
        lines += ['## Page copy to confirm', '']
        for path in tbc:
            val = state.get('field_texts', {}).get(path, '').strip()
            snippet = f' — current draft: "{val[:120]}"' if val else ''
            lines.append(f'- `{path}`{snippet}')
        lines.append('')
    if state['open_claims']:
        lines += ['## Facts & claims to confirm', '']
        for item in state['open_claims']:
            lines.append(f'- `{item["path"]}` ({item["reason"]}): "{item["match"]}"')
        lines.append('')
    if len(lines) == 4:
        lines.append('No open questions or placeholders remain.')
    return '\n'.join(lines).rstrip() + '\n'


def launch_check(root, state):
    """Read-only pre-flight launch check. Returns (report_text, exit_code)."""
    import site_state
    import tomllib
    blockers, notes = [], []
    _, build_errors = site_state.build_evidence(root, root / 'public')
    if build_errors:
        blockers.append('Build is out of date — run ./wf check')
    if state['open_claims']:
        blockers.append(f'{len(state["open_claims"])} open claim(s) — confirm in preset approved_claims or rewrite')
    if state['placeholders']:
        blockers.append(f'{len(state["placeholders"])} placeholder/sample field(s) remain — run ./wf questions')
    if not state['content_review_current']:
        blockers.append(f'Owner content review is not current ({len(state["changed_fields"])} changed) — run ./wf review then ./wf approve --by NAME')
    if not build_errors:
        import factory
        menu = factory.internal_links(factory.site_block((root / 'data/site.yaml').read_text(), 'navigation').group(0))
        absent = sorted(url for url in menu if not (root / 'public' / url.strip('/') / 'index.html').is_file())
        if absent:
            notes.append('data/site.yaml lists menu links to pages this site does not have, so visitors never see them: ' + ', '.join(absent))
    exports = sorted(root.glob('enquiries*.*'))
    if exports:
        blockers.append('Enquiry export file(s) still in project root: ' + ', '.join(p.name for p in exports))
    hugo_cfg = tomllib.loads((root / 'hugo.toml').read_text()) if (root / 'hugo.toml').is_file() else {}
    params = {k.lower(): v for k, v in hugo_cfg.get('params', {}).items()}
    turnstile_key = str(params.get('turnstilesitekey', '')).strip()
    preset = site_state.selected(root)
    privacy_text = json.dumps(preset.get('sections', {}).get('privacy', ''))
    if 'turnstile' in privacy_text.lower() and not turnstile_key:
        blockers.append('Privacy page mentions Cloudflare Turnstile, but hugo.toml params.turnstileSiteKey is empty')
    wrangler_path = root / 'wrangler.toml'
    if wrangler_path.is_file():
        w = tomllib.loads(wrangler_path.read_text())
        if str(w.get('vars', {}).get('ENQUIRY_ENABLED', 'false')).lower() == 'true':
            blockers.append('wrangler.toml has ENQUIRY_ENABLED = "true" committed; keep "false" and enable via deploy workflow')
        if not w.get('kv_namespaces'):
            notes.append('wrangler.toml has no ENQUIRY KV namespace configured (fine if contact form stays off)')
    notes.append('Before deploying with Accept enquiries enabled: ensure Cloudflare Pages has the 4 email secrets, NOTIFICATION_WEBHOOK, or STORE_ONLY = "true".')
    lines = ['Launch pre-flight: ' + ('READY' if not blockers else f'{len(blockers)} blocker(s) found')]
    lines += [f'  [BLOCKER] {b}' for b in blockers]
    lines += [f'  [NOTE]    {n}' for n in notes]
    return '\n'.join(lines), (1 if blockers else 0)


def cost_report(root):
    """Summarize AI draft token usage recorded in reports/usage.jsonl."""
    log = root / 'reports/usage.jsonl'
    if not log.is_file():
        return 'No AI draft usage recorded yet (reports/usage.jsonl not found).'
    calls, inp, out, by_model = 0, 0, 0, {}
    for line in log.read_text().splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        calls += 1
        i_tok = int(entry.get('input_tokens') or 0)
        o_tok = int(entry.get('output_tokens') or 0)
        inp += i_tok
        out += o_tok
        model = entry.get('served_by') or entry.get('requested') or 'unknown'
        m = by_model.setdefault(model, [0, 0, 0])
        m[0] += 1
        m[1] += i_tok
        m[2] += o_tok
    lines = [f'AI draft usage: {calls} call(s), {inp:,} input tokens, {out:,} output tokens.']
    for model, (c, i_t, o_t) in sorted(by_model.items()):
        lines.append(f'  - {model}: {c} call(s), {i_t:,} in / {o_t:,} out')
    return '\n'.join(lines)

def summary(status, shown=8):
    """Short plain-text status; ./wf status --json gives every field."""
    def listed(label, items):
        more = f' (+{len(items) - shown} more, see --json)' if len(items) > shown else ''
        return [f'{label}: {len(items)}{more}'] + [f'  - {item}' for item in items[:shown]]
    lines = [status['project'], 'Build: ' + ('current' if status['build_current'] else 'out of date')]
    lines += [f'  - {problem}' for problem in status['build_problems']]
    lines += listed('Open claims', [f'{c["path"]}: {c["reason"]} — "{c["match"]}"' for c in status['open_claims']])
    lines += listed('To be confirmed', [p for p in status['placeholders'] if p not in status['samples']])
    lines += listed('Starter wording not yet rewritten', status['samples']) if status['samples'] else []
    review = status['owner_review']
    lines += [f'Owner review: {review}'] if review != 'changed' else listed('Changed since owner review', status['changed_fields'])
    lines += [f'{name} holds visitors\' messages, saved {days} days ago. Delete it once each has a reply or a decision.'
              for name, days in status.get('exports', [])]
    return '\n'.join(lines + [f'Next: {status["next_action"]}'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='commands:\n' + '\n'.join(f'  {name:<13} {text}' for name, text in COMMANDS.items()))
    parser.add_argument('command', nargs='?', default='status', choices=list(COMMANDS), metavar='command')
    argv = sys.argv[1:] if argv is None else list(argv)
    # These hand their arguments to a script with its own help, so "./wf new --help" must reach it.
    if argv and argv[0] in ('new', 'open', 'eject', 'upgrade', 'stage', 'package', 'care', 'inbox', 'handover'):
        args, rest = argparse.Namespace(command=argv[0]), argv[1:]
    else:
        args, rest = parser.parse_known_args(argv)
    try:
        if args.command == 'new':
            return call('new_site.py', *(rest or ['--guided']))
        if args.command == 'open':
            return call('build.py', '--serve', *rest)
        if args.command == 'eject':
            return call('eject.py', *rest)
        if args.command == 'upgrade':
            if not (ROOT / 'scripts/upgrade.py').is_file():
                raise ValueError('run ./wf upgrade from the factory, not from a client copy')
            return call('upgrade.py', *rest)
        if args.command == 'stage':
            if not (ROOT / 'scripts/stage.py').is_file():
                raise ValueError('run ./wf stage from the factory, not from a client copy')
            return call('stage.py', *rest)
        if args.command == 'package':
            if not (ROOT / 'scripts/package.py').is_file():
                raise ValueError('run ./wf package from the factory, not from a client copy')
            return call('package.py', *rest)
        if args.command == 'care':
            return call('care.py', *rest)
        if args.command == 'inbox':
            return call('enquiries.py', *(rest or ['inbox']))
        if args.command == 'handover':
            return call('handover.py', '--build', *rest)
        if args.command == 'preview-plan':
            if len(rest) != 2:
                parser.error('preview-plan needs PLAN_JSON NEW_DESTINATION; your paid draft is reused without another API call')
            return call('factory_run.py', '--plan', rest[0], rest[1], '--serve')
        if args.command == 'check':
            for script, options in [('build.py', []), ('claims.py', ['--strict']), ('contrast.py', [])]:
                code = call(script, *options)
                if code:
                    return code
            return 0
        if args.command == 'facts':
            try:
                return facts(ROOT)
            except (EOFError, KeyboardInterrupt):
                print('\nCancelled. data/site.yaml is unchanged.')
                return 1
        if args.command == 'backup':
            print(backup(ROOT))
            return 0
        if args.command == 'restore':
            if len(rest) != 2:
                parser.error('restore needs ARCHIVE NEW_DESTINATION')
            print(restore(Path(rest[0]).expanduser(), rest[1]))
            return 0
        if args.command == 'cost':
            print(cost_report(ROOT))
            return 0
        import factory
        import site_state
        # A broken preset is the thing status exists to explain, so it is reported, not crashed on.
        broken = factory.validate(ROOT)
        if broken:
            if '--json' in rest:
                import report
                return report.emit(broken)
            raise ValueError('the site does not validate, so nothing else can be checked yet:\n  ' + '\n  '.join(broken))
        state = site_state.readiness(ROOT)
        if args.command == 'review':
            rev_parser = argparse.ArgumentParser(prog='./wf review', description='Show changed content grouped by page.')
            rev_parser.add_argument('--page', help='Show only one page slug')
            rev_args = rev_parser.parse_args(rest)
            print(review_diff(ROOT, state, page_filter=rev_args.page))
            return 0
        if args.command == 'questions':
            q_parser = argparse.ArgumentParser(prog='./wf questions', description='Generate a client questionnaire from open placeholders.')
            q_parser.add_argument('-o', '--output', help='Write Markdown questionnaire to a file')
            q_args = q_parser.parse_args(rest)
            md = client_questions(ROOT, state)
            if q_args.output:
                Path(q_args.output).write_text(md)
                print(f'Wrote client questionnaire to {q_args.output}')
            else:
                sys.stdout.write(md)
            return 0
        if args.command == 'launch-check':
            text, code = launch_check(ROOT, state)
            print(text)
            return code
        if args.command == 'approve':
            review_parser = argparse.ArgumentParser(prog='./wf approve', description='Record owner review of the exact current content.')
            review_parser.add_argument('--by', required=True, help='Person who actually reviewed the facts and asset rights')
            review_parser.add_argument('--page', help='Approve only one page slug (merges into existing content-review.json)')
            review_parser.add_argument('--keep-sample-text', action='store_true',
                                       help='The owner read the unchanged starter wording and wants to keep it. Wording that calls itself fictional or a sample is still refused')
            review_args = review_parser.parse_args(rest)
            if not review_args.by.strip():
                parser.error('Reviewer must not be empty.')
            errors = site_state.build_evidence(ROOT, ROOT / 'public')[1]
            if errors:
                raise ValueError('The build is out of date, so the owner has not seen this content. Run ./wf open first.\n  ' + '\n  '.join(errors[:5]))
            kept = {}
            if review_args.keep_sample_text:
                kept = {path: text for path, text in site_state.prose(site_state.selected(ROOT), ROOT)
                        if path in state['samples'] and not site_state.FICTIONAL.search(text)}
                state['placeholders'] = [path for path in state['placeholders'] if path not in kept]
            if state['open_claims'] or state['placeholders']:
                raise ValueError('Open claims/placeholders remain. Review ./wf status and confirm exact claims before approving.')
            path = ROOT / 'data/content-review.json'
            if review_args.page:
                preset = site_state.selected(ROOT)
                if review_args.page not in preset['pages']:
                    raise ValueError(f'Unknown page {review_args.page!r}. Choose one of: {", ".join(preset["pages"])}.')
                page_sections = {spec.get('content') for spec in preset['pages'][review_args.page].get('sections', [])}
                matches_page = lambda p: p.startswith(f'pages.{review_args.page}.') or (
                    p.startswith('sections.') and p.split('.')[1].split('[')[0] in page_sections)
                existing_fields = dict(state.get('reviewed_fields', {}))
                existing_texts = dict(state.get('reviewed_texts', {}))
                for p, digest in state['fields'].items():
                    if matches_page(p):
                        existing_fields[p] = digest
                        if p in state['field_texts']:
                            existing_texts[p] = state['field_texts'][p]
                fields_to_save, texts_to_save = existing_fields, existing_texts
            else:
                fields_to_save, texts_to_save = state['fields'], state['field_texts']
            record = dict(version=1, reviewer=review_args.by.strip(), reviewed_at=datetime.now(timezone.utc).isoformat(),
                          fields=fields_to_save, texts=texts_to_save, scope='rendered-content-and-asset-rights')
            if kept:
                record['kept_samples'] = sorted(map(site_state.text_hash, kept.values()))
            pending = path.with_suffix('.json.tmp')
            pending.write_text(json.dumps(record, indent=2, ensure_ascii=False) + '\n')
            pending.replace(path)
            scope_msg = f' for page "{review_args.page}"' if review_args.page else ''
            print(f'Owner content review recorded{scope_msg}. Rebuild to bind it to the output; this does not publish anything.')
            return 0
        receipt, errors = site_state.build_evidence(ROOT, ROOT / 'public')
        # Before any owner review every field counts as changed, so the list says nothing; report "none yet".
        review = 'current' if state['content_review_current'] else 'changed' if state['reviewed'] else 'none yet'
        # Same order approve enforces: a current build, no open claims or placeholders, then the owner's review.
        next_action = ('./wf open' if errors
                       else 'Confirm the open claims and "To be confirmed" items, and rewrite the starter wording' if state['open_claims'] or state['placeholders']
                       else './wf approve --by NAME once the owner has reviewed the content' if review == 'none yet'
                       else 'Review the listed content fields' if review == 'changed' else './wf handover')
        output = dict(project=site_state.selected(ROOT)['name'], source=str(ROOT),
                      build_current=not errors, build_problems=errors, release_id=receipt['release_id'] if receipt else None,
                      open_claims=state['open_claims'], placeholders=state['placeholders'], samples=state['samples'], owner_review=review,
                      changed_fields=state['changed_fields'] if review == 'changed' else [],
                      content_review_current=state['content_review_current'], next_action=next_action,
                      # Enquiry exports outlive the 90-day store, so they are named until they are deleted.
                      exports=[[path.name, int((time.time() - path.stat().st_mtime) // 86400)] for path in sorted(ROOT.glob('enquiries*.*'))])
        if '--json' in rest:
            print(json.dumps(output, indent=2, ensure_ascii=False))
        else:
            print(summary(output))
        return 0
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        print(f'Cannot complete {args.command}: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
