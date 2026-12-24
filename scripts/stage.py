#!/usr/bin/env python3
"""Publish a site to development staging at https://<client>.258webco.com/

  python3 scripts/stage.py [SITE_FOLDER]     # default: this project
  ./wf stage [SITE_FOLDER]
  ./wf stage [SITE_FOLDER] --draft           # stage it although claims are still unconfirmed

<client> is the project name in the site's wrangler.toml, made from the client's name, so two
clients on one preset never share a link. reports/staging.json records which folder owns each link.
That address is the link a client gets during development. Each site is its own static-only
Cloudflare Worker, stage-<client>, in the 258webco account; wrangler creates the DNS record
and certificate for the subdomain. When the client takes ownership, their site moves to their
own Cloudflare account and domain (docs/operator-guide.md), and this one is removed with
`npx wrangler delete --name stage-<client>`.

Staging is never a release:
- always noindex (page tag, robots.txt, and an X-Robots-Tag header), with the contact form off;
- static files only: no Functions and no KV, so no enquiry can be stored; dotfiles are not uploaded;
- the live 258webco site and any client's own Cloudflare account are not touched.
Anyone with the link can open a staged page, so the words on it are checked first:
- content the owner has not approved (`./wf approve`) is staged with a "Draft for review" line on every page;
- a site with unconfirmed claims (`./wf status`) is refused, unless --draft says a labelled draft is wanted.
Needs `npx wrangler login` once.
"""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = '258webco.com'
# Subdomains that already mean something on the studio domain (sending address, site variants).
RESERVED = {'www', 'mail', 'email', 'forms', 'api', 'staging', 'preview'}
# The Wrangler that preview.yml and check_contact.sh pin. WRANGLER overrides it (the tests use a stand-in).
WRANGLER_VERSION = (ROOT / '.wrangler-version').read_text().strip() if (ROOT / '.wrangler-version').is_file() else '4.136.2'
WRANGLER = shlex.split(os.environ.get('WRANGLER', f'npx --yes wrangler@{WRANGLER_VERSION}'))
# Uses the site's own .notice style: the CSP allows no inline styles.
DRAFT_BANNER = '<p class="notice" role="note">Draft for review. This content is not approved for publishing.</p>'


def label(site):
    """DNS label from the client's project name; 57 characters leaves room for the "stage-" Worker prefix."""
    slug = str(tomllib.loads((site / 'wrangler.toml').read_text()).get('name') or '')
    name = re.sub(r'[^a-z0-9]+', '-', slug.lower())[:57].strip('-')
    if not name or name in RESERVED:
        raise ValueError(f'{slug!r} cannot be a staging subdomain of {DOMAIN}; change "name" in its wrangler.toml.')
    return name


def claim_link(name, site, register=None):
    """Record that this folder owns the link; refuse when a different, existing folder already does."""
    register = register or ROOT / 'reports/staging.json'
    owners = json.loads(register.read_text()) if register.is_file() else {}
    owner = owners.get(name)
    if owner and owner != str(site) and Path(owner).is_dir():
        raise ValueError(f'https://{name}.{DOMAIN}/ already belongs to {owner}. '
                         f'Change "name" in {site}/wrangler.toml to give this site its own link.')
    register.parent.mkdir(parents=True, exist_ok=True)
    register.write_text(json.dumps({**owners, name: str(site)}, indent=2) + '\n')


def stage(site=None, draft=False):
    site = Path(site or ROOT).expanduser().resolve()
    if not (site / 'data/factory.json').is_file() or not (site / 'scripts/build.py').is_file():
        raise ValueError(f'{site} is not a factory site: it needs data/factory.json and scripts/build.py.')
    name = label(site)
    claim_link(name, site)
    host = f'{name}.{DOMAIN}'
    sys.path.insert(0, str(ROOT / 'scripts'))
    import site_state
    state = site_state.readiness(site)
    if state['open_claims'] and not draft:
        raise ValueError(f'{len(state["open_claims"])} claim(s) on this site are not confirmed (see ./wf status). '
                         'Confirm them, or stage a labelled draft with --draft.')
    import build
    # A client copy has no pinned tools of its own; the master lends its Hugo and Sass.
    env = {**build.environment(), 'HUGO_PARAMS_NOINDEX': 'true', 'HUGO_PARAMS_FORMENABLED': 'false'}
    with tempfile.TemporaryDirectory(prefix='factory-stage-') as temporary:
        work = Path(temporary)
        output = work / 'output'
        # Built to a temporary folder, so the site's own public/ and its build receipt stay as they were.
        built = subprocess.run([sys.executable, str(site / 'scripts/build.py'), '--destination', str(output),
                                '--base-url', f'https://{host}/'], cwd=site, env=env, capture_output=True, text=True)
        if built.returncode:
            raise ValueError('Staging build failed:\n' + (built.stderr or built.stdout).strip()[-2000:])
        if any('data-enabled=true' in page.read_text() for page in output.rglob('index.html')):
            raise ValueError('Refusing to stage: a page was built with the contact form on.')
        if not state['content_review_current']:
            for page in output.rglob('*.html'):
                page.write_text(re.sub(r'(<body\b[^>]*>)', lambda m: m.group(1) + DRAFT_BANNER, page.read_text(), count=1))
        # Pages hides dotfiles with functions/_middleware.js; a static Worker simply never uploads them.
        (output / '.assetsignore').write_text('.*\n!.well-known\n')
        with (output / '_headers').open('a') as headers:
            headers.write('\n/*\n  X-Robots-Tag: noindex, nofollow\n')
        config = dict(name=f'stage-{name}', compatibility_date='2026-01-01', workers_dev=False, preview_urls=False,
                      assets=dict(directory='output', not_found_handling='404-page', html_handling='auto-trailing-slash'),
                      routes=[dict(pattern=host, custom_domain=True)])
        (work / 'wrangler.json').write_text(json.dumps(config, indent=2))
        # Deployed from the temporary folder, so the site's wrangler.toml and functions/ stay out of staging.
        done = subprocess.run([*WRANGLER, 'deploy', '--config', str(work / 'wrangler.json')], cwd=work,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise ValueError('wrangler deploy failed (has `npx wrangler login` been run?):\n'
                         + (done.stderr or done.stdout).strip()[-2000:])
    return dict(ok=True, url=f'https://{host}/', worker=f'stage-{name}', site=str(site),
                draft=not state['content_review_current'], open_claims=len(state['open_claims']))


def list_staged(register=None):
    """Show all staging links recorded in reports/staging.json."""
    register = register or ROOT / 'reports/staging.json'
    owners = json.loads(register.read_text()) if register.is_file() else {}
    if not owners:
        print('No staged sites recorded.')
        return 0
    for name, folder in sorted(owners.items()):
        exists = 'ok' if Path(folder).is_dir() else 'missing folder'
        print(f'https://{name}.{DOMAIN}/  worker=stage-{name}  {folder} ({exists})')
    return 0


def unstage(target, register=None):
    """Remove a staged Worker (stage-<label>) and drop its entry from reports/staging.json."""
    register = register or ROOT / 'reports/staging.json'
    owners = json.loads(register.read_text()) if register.is_file() else {}
    name = target
    candidate = Path(target).expanduser()
    if (candidate / 'wrangler.toml').is_file():
        name = label(candidate.resolve())
    name = re.sub(r'^stage-', '', name.strip().lower())
    if not name or name in RESERVED:
        raise ValueError(f'{target!r} is not a valid staging label or site folder.')
    done = subprocess.run([*WRANGLER, 'delete', '--name', f'stage-{name}', '--force'],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise ValueError('wrangler delete failed:\n' + (done.stderr or done.stdout).strip()[-2000:])
    if name in owners:
        owners.pop(name, None)
        register.write_text(json.dumps(owners, indent=2) + '\n')
    print(f'Removed stage-{name} (https://{name}.{DOMAIN}/).')
    return 0


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if any(a in ('-h', '--help') for a in args):
        print(__doc__.strip())
        return 0
    if args == ['--list']:
        return list_staged()
    if args and args[0] == '--unstage':
        if len(args) != 2:
            print('Usage: ./wf stage --unstage <client-label-or-folder>', file=sys.stderr)
            return 2
        try:
            return unstage(args[1])
        except (OSError, ValueError) as error:
            print(f'Cannot unstage: {error}', file=sys.stderr)
            return 1
    draft = '--draft' in args
    args = [a for a in args if a != '--draft']
    if len(args) > 1 or any(a.startswith('-') for a in args):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        result = stage(args[0] if args else None, draft)
    except (OSError, ValueError) as error:
        print(f'Cannot stage: {error}', file=sys.stderr)
        return 1
    print(f'Staged {result["site"]} at {result["url"]} (noindex, contact form off'
          + (', every page marked "Draft for review"' if result['draft'] else '') + ').')
    return 0


if __name__ == '__main__':
    sys.exit(main())
