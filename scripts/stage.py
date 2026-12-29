#!/usr/bin/env python3
"""Publish a site to development staging at https://<client>.258webco.com/

  python3 scripts/stage.py [SITE_FOLDER]     # default: this project
  ./wf stage [SITE_FOLDER]
  ./wf stage [SITE_FOLDER] --draft           # stage it although claims are still unconfirmed
  ./wf stage [SITE_FOLDER] --replace         # take an address that is already in use
  ./wf stage --list                          # every link this factory published
  ./wf stage --unstage <client>              # remove one

<client> is the project name in the site's wrangler.toml, made from the client's name, so two
clients on one preset never share a link. reports/staging.json records which folder owns each link.
Wrangler replaces whatever is already on an address, so one that is in use and not in that list is
refused unless --replace says it may go.
That address is the link a client gets during development. Each site is its own static-only
Cloudflare Worker, stage-<client>, in the 258webco account; wrangler creates the DNS record
and certificate for the subdomain. When the client takes ownership, their site moves to their
own Cloudflare account and domain (docs/operator-guide.md), and --unstage removes this one.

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
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import tomllib
import doctor

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = '258webco.com'
# Subdomains that already mean something on the studio domain (sending address, site variants).
RESERVED = {'www', 'mail', 'email', 'forms', 'api', 'staging', 'preview'}
REGISTER = ROOT / 'reports/staging.json'  # which folder owns each link
WRANGLER = doctor.wrangler()
# Uses the site's own .notice style: the CSP allows no inline styles.
DRAFT_BANNER = '<p class="notice" role="note">Draft for review. This content is not approved for publishing.</p>'


def label(site):
    """DNS label from the client's project name; 57 characters leaves room for the "stage-" Worker prefix."""
    slug = str(tomllib.loads((site / 'wrangler.toml').read_text()).get('name') or '')
    name = re.sub(r'[^a-z0-9]+', '-', slug.lower())[:57].strip('-')
    if not name or name in RESERVED:
        raise ValueError(f'{slug!r} cannot be a staging subdomain of {DOMAIN}; change "name" in its wrangler.toml.')
    return name


def staged():
    """{link name: site folder} for every link this factory published."""
    if not REGISTER.is_file():
        return {}
    try:
        return json.loads(REGISTER.read_text())
    except ValueError as error:
        raise ValueError(f'{REGISTER} is damaged ({error}). Restore it from a ./wf backup, or delete it and '
                         'stage each live site again with --replace.') from error


def in_use(host):
    """True when DNS already answers for this address, whoever set it up."""
    # ponytail: a record that points nowhere, or holds only mail or text entries, is not seen. Asking
    # Cloudflare for the zone's records would see it, but needs an API token this script does not hold.
    try:
        return bool(socket.getaddrinfo(host, 443))
    except socket.gaierror as error:
        if error.errno in (socket.EAI_NONAME, getattr(socket, 'EAI_NODATA', None)):
            # A Mac with no working DNS says "unknown name" for every address. Believe it only when the studio's own address answers.
            try:
                socket.getaddrinfo(DOMAIN, 443)
                return False
            except socket.gaierror:
                pass
        raise ValueError(f'Cannot tell whether https://{host}/ is free: {error.strerror}. Try again when the network is back.') from error


def check_link(name, site, replace=False):
    """Refuse a link that belongs to another site folder, or an address something else already uses."""
    owner = staged().get(name)
    if owner == str(site):
        return
    if owner and Path(owner).is_dir():
        raise ValueError(f'https://{name}.{DOMAIN}/ already belongs to {owner}. '
                         f'Change "name" in {site}/wrangler.toml to give this site its own link.')
    if not replace and in_use(f'{name}.{DOMAIN}'):
        raise ValueError(f'https://{name}.{DOMAIN}/ is already in use, and reports/staging.json does not list it as this '
                         f'site. Staging would replace what is there. Change "name" in {site}/wrangler.toml to use another '
                         'link, or run ./wf stage with --replace if what is there can go. An address you just unstaged can '
                         'take a few minutes to clear.')


def record_link(name, site):
    REGISTER.parent.mkdir(parents=True, exist_ok=True)
    REGISTER.write_text(json.dumps({**staged(), name: str(site)}, indent=2) + '\n')


def stage(site=None, draft=False, replace=False):
    site = Path(site or ROOT).expanduser().resolve()
    if not (site / 'data/factory.json').is_file() or not (site / 'scripts/build.py').is_file():
        raise ValueError(f'{site} is not a factory site: it needs data/factory.json and scripts/build.py.')
    name = label(site)
    check_link(name, site, replace)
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
        # Inside the existing /* rule: Cloudflare keeps only the last rule for a path, so a second one
        # would drop every security header.
        headers = output / '_headers'
        text, found = re.subn(r'(?m)^/\*[ \t]*$', '/*\n  X-Robots-Tag: noindex, nofollow', headers.read_text())
        if found != 1:
            raise ValueError(f'static/_headers must have exactly one /* rule, not {found}.')
        headers.write_text(text)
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
    record_link(name, site)
    return dict(ok=True, url=f'https://{host}/', worker=f'stage-{name}', site=str(site),
                draft=not state['content_review_current'], open_claims=len(state['open_claims']))


def list_staged():
    """Show all staging links recorded in reports/staging.json."""
    owners = staged()
    if not owners:
        print('No staged sites recorded.')
        return 0
    for name, folder in sorted(owners.items()):
        exists = 'ok' if Path(folder).is_dir() else 'missing folder'
        print(f'https://{name}.{DOMAIN}/  worker=stage-{name}  {folder} ({exists})')
    return 0


def unstage(target):
    """Remove a staged Worker (stage-<label>) and drop its entry from reports/staging.json."""
    owners = staged()
    name = target.strip().lower()
    candidate = Path(target).expanduser()
    if (candidate / 'wrangler.toml').is_file():
        name = label(candidate.resolve())
    elif name not in owners and name.removeprefix('stage-') in owners:
        name = name.removeprefix('stage-')  # the Worker's name was typed; a link may itself start with "stage-"
    if not name or name in RESERVED:
        raise ValueError(f'{target!r} is not a valid staging label or site folder.')
    # Not from the factory folder: Wrangler refuses to delete a Worker inside a Pages project.
    with tempfile.TemporaryDirectory(prefix='factory-stage-') as elsewhere:
        done = subprocess.run([*WRANGLER, 'delete', '--name', f'stage-{name}', '--force'], cwd=elsewhere,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)
    # Cloudflare's two "no such Worker" answers: it was already removed, for example in the dashboard.
    gone = re.search(r'\[code:\s+(10007|10090)\]', done.stderr + done.stdout)
    if done.returncode and not gone:
        raise ValueError('wrangler delete failed:\n' + (done.stderr or done.stdout).strip()[-2000:])
    if done.returncode and name not in owners:
        raise ValueError(f'No staging link named {name!r}, here or on Cloudflare. Use the name in the link: ./wf stage --list.')
    if owners.pop(name, None):
        REGISTER.write_text(json.dumps(owners, indent=2) + '\n')
    print(f'stage-{name} was already gone from Cloudflare.' if done.returncode else f'Removed stage-{name} (https://{name}.{DOMAIN}/).')
    return 0


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if any(a in ('-h', '--help') for a in args):
        print(__doc__.strip())
        return 0
    if args == ['--list']:
        try:
            return list_staged()
        except ValueError as error:
            print(f'Cannot list: {error}', file=sys.stderr)
            return 1
    if args and args[0] == '--unstage':
        if len(args) != 2:
            print('Usage: ./wf stage --unstage <client-label-or-folder>', file=sys.stderr)
            return 2
        try:
            return unstage(args[1])
        except (OSError, ValueError) as error:
            print(f'Cannot unstage: {error}', file=sys.stderr)
            return 1
    flags = {'--draft', '--replace'} & set(args)
    args = [a for a in args if a not in flags]
    if len(args) > 1 or any(a.startswith('-') for a in args):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        result = stage(args[0] if args else None, '--draft' in flags, '--replace' in flags)
    except (OSError, ValueError) as error:
        print(f'Cannot stage: {error}', file=sys.stderr)
        return 1
    print(f'Staged {result["site"]} at {result["url"]} (noindex, contact form off'
          + (', every page marked "Draft for review"' if result['draft'] else '') + ').')
    return 0


if __name__ == '__main__':
    sys.exit(main())
