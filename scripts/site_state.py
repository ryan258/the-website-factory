"""Shared source scope, effective settings, and revision-bound build evidence.

Receipts describe local evidence, not owner approval. No credentials or source copy
are included in the public release identifier.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import tomllib

import claims

INPUT_DIRS = ('assets', 'content', 'data', 'layouts', 'static', 'functions', 'scripts')
INPUT_FILES = ('hugo.toml', '.hugo-version', '.sass-version', 'wrangler.toml')
RECEIPT = '.factory-receipt.json'
RELEASE = 'factory-release.json'
SAMPLES = 'data/sample-copy.json'
# Wording that says it is not real. An owner may keep neutral starter wording, never this.
FICTIONAL = re.compile(r'(?i)\b(?:fictional|illustrative|samples?|placeholder)\b|\bexample (?:business|composition|details|privacy)\b')


def hash_json(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def settings(root, env=None, base_url=None, workshop=None):
    env = os.environ if env is None else env
    unsupported = sorted(key for key in env if key in ('HUGO_CONFIG', 'HUGO_DATADIR', 'HUGO_CONTENTDIR', 'HUGO_LAYOUTDIR',
                                                       'HUGO_STATICDIR', 'HUGO_THEMESDIR', 'HUGO_PARAMS'))
    if unsupported:
        raise ValueError('Untracked Hugo source/settings overrides: ' + ', '.join(unsupported) + '. Use the project files and supported build flags.')
    config = tomllib.loads((Path(root) / 'hugo.toml').read_text())
    params = {key.lower(): value for key, value in config.get('params', {}).items()}
    def boolean(key, default):
        value = env.get('HUGO_PARAMS_' + key.upper(), params.get(key, default))
        if isinstance(value, bool):
            return value
        if str(value).lower() not in ('true', 'false'):
            raise ValueError(f'{key} must be true or false')
        return str(value).lower() == 'true'
    factory = json.loads((Path(root) / 'data/factory.json').read_text())
    preset = selected(root)
    deployment_file = Path(root) / 'wrangler.toml'
    deployment = tomllib.loads(deployment_file.read_text()) if deployment_file.is_file() else {}
    return dict(noindex=boolean('noindex', True), form_enabled=boolean('formenabled', False),
                form_action=env.get('HUGO_PARAMS_FORMACTION', params.get('formaction', '')).strip(),
                base_url=base_url or env.get('HUGO_BASEURL', config.get('baseURL', '')),
                language=env.get('HUGO_LOCALE', config.get('locale', config.get('languageCode', 'en'))),  # hugo.toml sets "locale"
                intake_enabled=str(deployment.get('vars', {}).get('ENQUIRY_ENABLED', 'not set')).lower(),
                override_digests={key: hashlib.sha256(str(value).encode()).hexdigest() for key, value in env.items() if key.startswith('HUGO_')},
                contact_mode=preset.get('contact_mode', 'off' if preset.get('site_type') == 'creator' else 'inquiry'),
                workshop=factory.get('workshop', False) if workshop is None else workshop)


def selected(root):
    config = json.loads((Path(root) / 'data/factory.json').read_text())
    return json.loads((Path(root) / 'data/presets' / f"{config['preset']}.json").read_text())


def source_inventory(root):
    root = Path(root)
    paths = [root / name for name in INPUT_FILES if (root / name).is_file()]
    for name in INPUT_DIRS:
        paths.extend(p for p in (root / name).rglob('*') if p.is_file()
                     and '__pycache__' not in p.parts and p.suffix not in ('.pyc', '.pyo') and p.name != '.DS_Store')
    return {p.relative_to(root).as_posix(): file_hash(p) for p in sorted(paths)}


def text_hash(text):
    return hashlib.sha256(text.strip().encode()).hexdigest()


def prose(preset, root):
    """(path, text) for wording a business should write itself: five words or more, so shared short
    labels such as "Get in touch" never count. The privacy page is excluded: it describes how the
    form really works, and its own "To be confirmed" date forces a review. A preset's "strings" are
    excluded too: they are form labels and table headings, which the factory wrote for that trade."""
    pages = {key: page for key, page in preset['pages'].items() if key != 'privacy'}
    strings = list(claims.rendered_strings({**preset, 'pages': pages}))
    strings += [(f'{path}:{number}', None, part) for path, _, whole in claims.content_strings({**preset, 'pages': pages}, root)
                if not path.endswith(('_index.md', 'contact/received.md')) for number, part in claims.paragraphs(whole)]
    return [(path, text) for path, _, text in strings if len(text.split()) >= 5 and not path.startswith('strings.')]


def record_samples(root):
    """Fingerprint a new copy's starter wording. Digests only, so the file holds no copy to ship by mistake."""
    digests = sorted({text_hash(text) for _, text in prose(selected(root), root)})
    (Path(root) / SAMPLES).write_text(json.dumps(dict(version=1, digests=digests), indent=1) + '\n')


def unchanged_samples(root, preset, kept):
    path = Path(root) / SAMPLES
    if not path.is_file():  # the factory itself, or a copy made before 2026-12-22
        return {}
    digests = set(json.loads(path.read_text())['digests'])
    return {where: text for where, text in prose(preset, root) if text_hash(text) in digests
            and (FICTIONAL.search(text) or text_hash(text) not in kept)}


def readiness(root, preset=None):
    """Identical full-site content scope for build, status, MCP and handover."""
    preset = selected(root) if preset is None else preset
    findings = claims.find(preset, root=root)
    strings = list(claims.rendered_strings(preset)) + list(claims.site_strings(root)) + list(claims.content_strings(preset, root))
    # The scaffold's sample site.yaml text ("awaiting confirmation/review") counts too, or a client
    # release ships the preview footer and sample address. Emails are skipped by the claims scan.
    unfinished = re.compile(r'(?i)to be confirmed|lorem ipsum|example\.invalid|awaiting (?:confirmation|review)')
    gaps = {path for path, _, text in strings if unfinished.search(text)}
    site = Path(root) / 'data/site.yaml'
    if site.is_file():
        gaps |= {f'data/site.yaml:{n}' for n, line in enumerate(site.read_text().splitlines(), 1)
                 if unfinished.search(line) and not line.lstrip().startswith('#')}
        # A client copy (it has a starter fingerprint) cannot ship "Sample project. This client is
        # fictional." The factory's own site keeps that notice: its sample work really is fictional.
        if (Path(root) / SAMPLES).is_file():
            gaps |= {path for path, _, text in claims.site_strings(root)
                     if path.startswith('data/site.yaml:') and FICTIONAL.search(text)}
    # The two YAML files are reviewed whole (below): their scan paths are line numbers, which move.
    fields = {path: hashlib.sha256(text.encode()).hexdigest() for path, _, text in strings
              if not path.startswith(('data/site.yaml:', 'data/contact.yaml:'))}
    field_texts = {path: text for path, _, text in strings
                   if not path.startswith(('data/site.yaml:', 'data/contact.yaml:'))}
    # Claims deliberately skip URLs and contact addresses. Review must still be
    # invalidated when those destinations, page order, or assets change.
    def walk(value, path):
        if isinstance(value, str):
            if unfinished.search(value):  # links and addresses too, which the claims scan skips
                gaps.add(path)
            fields[path] = hashlib.sha256(value.encode()).hexdigest()
            field_texts[path] = value
        elif isinstance(value, dict):
            for key, item in value.items():
                walk(item, f'{path}.{key}')
        elif isinstance(value, list):
            for i, item in enumerate(value):
                walk(item, f'{path}[{i}]')
    walk(preset['pages'], 'pages')
    for key in {spec['content'] for page in preset['pages'].values() for spec in page['sections']}:
        walk(preset['sections'][key], f'sections.{key}')
    walk(preset.get('strings') or {}, 'strings')
    for name in ('data/site.yaml', 'data/contact.yaml', 'data/strings.json'):
        if (Path(root) / name).is_file():
            fields[name] = file_hash(Path(root) / name)
    from factory import IMAGE_REF, referenced_assets
    site_images = set(IMAGE_REF.findall((Path(root) / 'data/site.yaml').read_text()))  # the logo
    for name in referenced_assets(preset, Path(root) / 'content') | site_images:
        asset = Path(root) / 'assets' / name
        if asset.is_file():
            fields['assets/' + name] = file_hash(asset)
    review_path = Path(root) / 'data/content-review.json'
    try:
        review = json.loads(review_path.read_text())
    except (OSError, ValueError):
        review = {}
    if not isinstance(review, dict):
        review = {}
    samples = unchanged_samples(root, preset, set(review.get('kept_samples') or []))
    gaps = sorted(gaps | set(samples))
    approved = review.get('fields', {}) if review.get('version') == 1 else {}
    if not isinstance(approved, dict):
        approved = {}
    changed = sorted(path for path, digest in fields.items() if approved.get(path) != digest)
    reviewed = bool(review.get('reviewer') and review.get('reviewed_at') and approved)
    reviewed_texts = review.get('texts', {}) if isinstance(review.get('texts'), dict) else {}
    return dict(scope='site', findings=findings, open_claims=[f for f in findings if not f['approved']], placeholders=gaps, samples=sorted(samples),
                fields=fields, field_texts=field_texts, reviewed_fields=approved, reviewed_texts=reviewed_texts,
                changed_fields=changed, reviewed=reviewed, content_review_current=reviewed and not changed)


def write_receipt(root, output, effective, inputs):
    if source_inventory(root) != inputs:
        raise ValueError('Source changed during the build. Rebuild the saved revision before publishing output.')
    if any((output / name).exists() for name in (RECEIPT, RELEASE, '.factory-build.json', '.factory-build.lock')):
        raise ValueError('Static sources contain a reserved factory receipt or release filename.')
    artifacts = {p.relative_to(output).as_posix(): file_hash(p) for p in sorted(output.rglob('*')) if p.is_file()}
    release_id = hash_json(dict(inputs=inputs, settings=effective, artifacts=artifacts))
    (output / RELEASE).write_text(json.dumps(dict(version=1, release_id=release_id)) + '\n')
    artifacts[RELEASE] = file_hash(output / RELEASE)
    receipt = dict(version=1, release_id=release_id, source_digest=hash_json(inputs), inputs=inputs,
                   settings=effective, artifacts=artifacts,
                   tools={name: (Path(root) / pin).read_text().strip()
                          for name, pin in [('hugo', '.hugo-version'), ('sass', '.sass-version')]})
    (output / RECEIPT).write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


def build_evidence(root, output):
    errors = []
    try:
        receipt = json.loads((Path(output) / RECEIPT).read_text())
        if receipt.get('version') != 1 or not isinstance(receipt.get('settings'), dict):
            raise ValueError('unsupported receipt')
        if not all(key in receipt['settings'] for key in ('noindex', 'form_enabled', 'base_url', 'contact_mode')):
            raise ValueError('incomplete effective settings')
        if hash_json(source_inventory(root)) != receipt['source_digest']:
            errors.append('Source has changed since this build. Rebuild before handover.')
        for name, expected in receipt['artifacts'].items():
            path = Path(output) / name
            if Path(name).is_absolute() or '..' in Path(name).parts or path.is_symlink():
                raise ValueError('unsafe artifact path')
            if not path.is_file() or file_hash(path) != expected:
                errors.append(f'Build artifact changed or missing: {name}')
        release = json.loads((Path(output) / RELEASE).read_text())
        if release.get('release_id') != receipt['release_id']:
            errors.append('Public release identifier does not match the build receipt.')
        return receipt, errors
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None, ['No valid build receipt found. Rebuild to record source and output evidence.']
