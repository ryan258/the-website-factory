#!/usr/bin/env python3
"""Turn a finished site into a folder the client owns: readable pages, contact form, Cloudflare settings, guides.

  python3 scripts/package.py SITE_FOLDER NEW_FOLDER --domain example.com
  ./wf package SITE_FOLDER NEW_FOLDER --domain example.com
  ./wf package --list                      # who has a packaged site, and whose contact form code is out of date

The folder goes into the client's own GitHub repository, and their own Cloudflare account publishes it.
README.md in it tells the client how to edit; SETUP.md is the checklist for whoever sets it up. This command
only writes the folder: nothing is uploaded, and the contact form refuses messages until SETUP.md switches it on.

It is one-way. Once the client edits their pages, packaging the site again would not include those edits, and
./wf upgrade cannot reach it. reports/packages.json remembers each site handed over (docs/operator-guide.md says
how to send one a fix).
"""
import argparse
from datetime import date
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / 'reports/packages.json'  # who has a packaged site
CONTACT = ROOT / 'functions/api/contact.js'
DOMAIN = re.compile(r'(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]')

WORKER = """// Sends the contact form to contact.js. Every other address is a plain file from site/.
import {onRequest} from './contact.js';

export default {
  fetch(request, env, ctx) {
    if (new URL(request.url).pathname === '/api/contact') {
      return onRequest({request, env, waitUntil: ctx.waitUntil.bind(ctx)});
    }
    return env.ASSETS.fetch(request);
  },
};
"""

# Lines starting "#:" are switched on during setup by deleting those two characters.
WRANGLER = """# Cloudflare settings for this website. SETUP.md says when to change each part.
# To switch on a line that starts with "#:", delete the "#:".
name = "{name}"
main = "worker.js"
compatibility_date = "2026-01-01"
workers_dev = true

# Going live (SETUP.md, Go live).
#: routes = [{{ pattern = "{domain}", custom_domain = true }}]

[assets]
directory = "site"
binding = "ASSETS"
run_worker_first = ["/api/*"]
not_found_handling = "404-page"
html_handling = "auto-trailing-slash"

# Where contact form messages are kept. Cloudflare creates this store on the first deploy.
[[kv_namespaces]]
binding = "ENQUIRY"

# Errors from the contact form show in Cloudflare under this Worker's Observability tab. The record of every
# request stays off: it would keep each visitor's IP address, and the privacy page does not say so.
[observability.logs]
enabled = true
invocation_logs = false

# Email for each message (SETUP.md, Contact form).
#: [[send_email]]
#: name = "EMAIL"
#: destination_address = "INBOX@EXAMPLE.COM"

[vars]
# The contact form refuses every message until this says "true".
ENQUIRY_ENABLED = "false"
#: EMAIL_FROM = "website@forms.{domain}"
#: EMAIL_TO = "INBOX@EXAMPLE.COM"
"""

README = """# {name}: editing your website

This is your website. Change a file here and the live site updates about a minute later.

## Change some words

1. Click the page in the list below.
2. Click the pencil (Edit this file).
3. Press Ctrl+F (Cmd+F on a Mac) and search for the words you want to change.
4. Change only the words. Leave everything inside `<` and `>` alone.
5. Click **Commit changes**, say what you changed, and confirm.
6. Wait a minute, then reload your website.

## Your pages

| Page | File |
| --- | --- |
{pages}

## Change something on every page

The menu and footer are repeated in every file. To change your phone number, hours or a menu word:

1. On this page, press the `.` key. An editor opens in your browser.
2. Press Ctrl+Shift+F (Cmd+Shift+F on a Mac) and search for the old text.
3. Replace it everywhere, then commit from the Source Control button on the left.

Your home page also lists your business details for Google, near the top, after
`application/ld+json`. Search for the old phone number or address there too.

## Swap a photo

1. Shrink your photo to about 1600 pixels wide and under 300 KB. Give it a short name with no spaces, such as
   `new-porch.jpg`. A similar shape to the old photo looks best.
2. Open the `site/images` folder, click **Add file → Upload files**, drop it in, and commit.
3. Open the page, search for `<img`, and find the photo by its `alt="..."` description.
4. Change `src="..."` to `src="/images/new-porch.jpg"`, and make the `alt` words describe the new photo. Commit.

## Undo a mistake

Nothing is ever lost. Open the file, click **History**, open the last good version, copy it back, and commit.
If the whole site looks wrong: Cloudflare → Workers & Pages → {worker} → Deployments → pick the last good one → Rollback.

## Leave these alone

`worker.js`, `contact.js`, `wrangler.toml`, `package.json`, `site/_headers`, `site/css` and `site/js` run the
site and the contact form. Your privacy page describes what the contact form keeps, so check before changing it.

## Stuck?

[Contact 258 Web Co.](https://258webco.com/contact/)
"""

SETUP = """# Setting up {name} on Cloudflare

For whoever sets the site up. The client owns every account. You are a guest in each one.

## 1. Accounts and domain (client, with you on a call)

- [ ] Client signs up at Cloudflare and turns on two-factor login.
- [ ] Client buys **{domain}** under Domain Registration. Domains are not refundable, so check the spelling.
- [ ] Client clicks the link in the domain verification email. Without it the domain stops working.
- [ ] Client invites you under Manage Account → Members as **Administrator**.
- [ ] Client signs up at GitHub, creates an empty **private** repository, and invites you to it.

## 2. Put the site in the repository (you)

In this folder:

```sh
git init -b main
git add .
git commit -m "Website"
git remote add origin <the repository address>
git push -u origin main
```

## 3. Connect GitHub to Cloudflare (client, so it keeps working without you)

- [ ] Workers & Pages → Create → Import a repository → pick the repository.
- [ ] Name it exactly **{worker}**. It must match `name` in `wrangler.toml`.
- [ ] Leave the build command empty and the deploy command as `npx wrangler deploy`. `package.json` sets its version.
- [ ] Open the `workers.dev` address it shows and look at every page.

## 4. Email on the domain (pick one)

A domain can use only one of these at a time.

- **Forwarding, free.** Compute → Email Service → Email Routing. Mail to `hello@{domain}` arrives in
  an inbox the client already has. Replies show that inbox's own address.
- **A real mailbox** (Zoho, Google Workspace, Microsoft 365). Add the provider's records under DNS. Replies come
  from `hello@{domain}`. Do not turn on Email Routing as well.

## 5. Contact form

{form}
## 6. Go live

- [ ] In `wrangler.toml`, delete `#:` from the `routes` line and set `workers_dev = false`. Commit.
- [ ] Open https://{domain}/ and check every page.
- [ ] Send `www` to the main address: DNS → add an `A` record named `www` pointing to `192.0.2.0`, Proxied.
      Then Rules → Redirect Rules → "Redirect from WWW to root".
- [ ] SSL/TLS → Edge Certificates → turn on **Always Use HTTPS**.
- [ ] From the factory, run `python3 scripts/smoke.py https://{domain} {smoke}`.

## 7. Local search

- [ ] Client claims or creates their Google Business Profile, and adds you as a manager.
- [ ] Name, address, phone and hours match the website exactly.
- [ ] Website link on the profile is `https://{domain}/`.
- [ ] Pick the closest main category. Add services, hours and real photos.
- [ ] Google Search Console: add {domain} as a Domain property, add the DNS record it gives you, then submit
      `https://{domain}/sitemap.xml`.
- [ ] Bing Webmaster Tools: import from Search Console.
- [ ] Fix old listings (Yelp, Facebook, Apple Business Connect) that show a different phone or address.
- [ ] Client asks recent customers for reviews. Never offer anything for them.

## 8. Hand over

- [ ] Watch the client change one sentence themselves, using README.md.
- [ ] Agree who looks after the site from here. If nobody does, remove your access to all three accounts.

Do not package this site again after the client starts editing. A new package would not have their changes.
"""

FORM_STEPS = """The form is on the page but refuses every message until this is done.

- [ ] Compute → Email Service → Email Sending: add **forms.{domain}** as a sending domain.
- [ ] Add the inbox that should get messages as a destination address. Its owner clicks the link in the email.
- [ ] In `wrangler.toml`, put that inbox in both `INBOX@EXAMPLE.COM` places and delete `#:` from the five email lines.
- [ ] Set `ENQUIRY_ENABLED = "true"`. Commit.
- [ ] Workers & Pages → {worker} → Settings → Variables and Secrets: add a secret `RATE_LIMIT_SALT` with any long random text.
{turnstile}- [ ] Send a real test message from the `workers.dev` address. Check that the email arrives and that Reply goes to the sender.
- [ ] Check that Storage & Databases → KV has a copy. Copies are deleted after 90 days.
- [ ] If the email does not arrive, open Workers & Pages → {worker} → Observability. The form says there what went wrong.

Do not skip the test. A form that looks fine and drops messages is worse than none.
"""
TURNSTILE_STEP = """- [ ] This site uses Cloudflare Turnstile. Make a widget in the client's account for {domain} and the
      `workers.dev` address you test on, put its site key in `site/contact/index.html` (`data-turnstile-key`),
      and add its secret as `TURNSTILE_SECRET`.
"""


def release_problems(state, effective, pages):
    """What eject does not check: the same extra gates build.py puts on a public release."""
    problems = []
    if not state['content_review_current']:
        problems.append('Content review is missing or stale. The owner records it with ./wf approve --by NAME.')
    if effective['contact_mode'] == 'inquiry' and 'privacy' not in pages:
        problems.append('The site has a contact form but no privacy page.')
    return problems


def one_photo(match):
    """The factory publishes each photo in several sizes. One file is what a person can swap, so keep the largest."""
    sizes = re.findall(r'([^\s,"]+) (\d+)w', match[0])
    image = re.search(r'<img [^>]*>', match[0])[0]
    if sizes:
        image = re.sub(r'(?<= )src="[^"]*"', lambda _: f'src="{max(sizes, key=lambda s: int(s[1]))[0]}"', image, count=1)
    return re.sub(r' (?:srcset|sizes)="[^"]*"', '', image)


def tidy(page):
    """Close the blank gaps templates leave, spread out the search-engine details, and make files safe to swap."""
    if '<pre' not in page:
        page = re.sub(r'\n(?:[ \t]*\n)+', '\n', page)
    page = re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)', lambda m: m[1] + '\n' + json.dumps(
        json.loads(m[2]), indent=2, ensure_ascii=False).replace('<', '\\u003c') + '\n' + m[3], page, flags=re.S)
    page = re.sub(r'<picture>.*?</picture>|<img [^>]*>', one_photo, page, flags=re.S)
    # An integrity hash makes a browser refuse a file after any edit. These files are the site's own.
    return re.sub(r' integrity="[^"]*"', '', page)


def finish(site):
    """Make Hugo's output safe to edit by hand."""
    for name in ('_routes.json', '.factory-build.json'):  # Cloudflare Pages and factory files
        (site / name).unlink(missing_ok=True)
    fingerprint = re.compile(r'(?:\.min)?\.[0-9a-f]{96}(?=\.(?:css|js)\b)')
    for path in [*site.glob('css/*'), *site.glob('js/*')]:
        plain = path.with_name(fingerprint.sub('', path.name))
        if plain != path and plain.exists():
            raise ValueError(f'Two files would both be called {plain.name}.')
        path.rename(plain)
    for path in site.rglob('*.html'):
        path.write_text(tidy(fingerprint.sub('', path.read_text())))
    shown = ''.join(p.read_text() for p in [*site.rglob('*.html'), *site.glob('css/*')])
    for path in (site / 'images').rglob('*_hu_*'):  # the smaller sizes one_photo dropped
        if path.name not in shown:
            path.unlink()
    # Files keep their names when edited, so browsers must check for a newer one instead of keeping it for a year.
    headers = site / '_headers'
    headers.write_text(re.sub(r'(?m)^/(?:css/\*|js/\*|images/\*|fonts/\*|\.factory-build\.json)\n(?:[ \t]+.*\n?)+', '', headers.read_text()))
    (site / '.assetsignore').write_text('.*\n!.well-known\n')


def page_list(site):
    def row(path):
        name = path.relative_to(site).as_posix()
        heading = re.search(r'<title>(.*?)</title>', path.read_text(), re.S).group(1)
        title = 'Page not found' if name == '404.html' else 'Home' if name == 'index.html' else html.unescape(heading).rsplit(' — ', 1)[0].replace('|', '\\|')
        return f'| {title} | [{name}](site/{name}) |'
    pages = sorted(site.rglob('*.html'), key=lambda p: (p != site / 'index.html', p.name == '404.html', p.as_posix()))
    return '\n'.join(map(row, pages))


def packaged():
    """{domain: details} for every finished site handed over as a package."""
    if not REGISTER.is_file():
        return {}
    try:
        return json.loads(REGISTER.read_text())
    except ValueError as error:
        raise ValueError(f'{REGISTER} is damaged ({error}). Restore it from a ./wf backup.') from error


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def list_packages():
    sites, current = packaged(), digest(CONTACT)
    if not sites:
        print('No packaged sites recorded.')
    for domain, site in sorted(sites.items()):
        # A fix put in that folder counts. Without the folder, go by the code that was handed over.
        theirs = Path(site['folder']) / 'contact.js'
        old = (digest(theirs) if theirs.is_file() else site['contact_js']) != current
        print(f'- {domain}: {site["name"]}, {site["packaged"]}, {site["folder"]}\n'
              f'  Contact form code: {"OLDER than the factory. See Send a fix to a packaged site, docs/operator-guide.md." if old else "current."}')


def package(source, destination, domain, draft=False):
    import build
    import check_site
    import new_site
    import site_state
    import stage
    source = Path(source).expanduser().resolve()
    destination = Path(destination).expanduser().absolute()
    if not (source / 'data/factory.json').is_file() or not (source / 'scripts/eject.py').is_file():
        raise ValueError(f'{source} is not a factory site: it needs data/factory.json and scripts/eject.py.')
    if not DOMAIN.fullmatch(domain):
        raise ValueError(f'{domain!r} is not a domain name. Use the bare name, such as example.com.')
    handed_over = {} if draft else packaged()  # read before any folder is written: a damaged list stops here
    if destination.exists():
        raise ValueError(f'{destination} already exists; choose a new folder.')
    if not destination.parent.is_dir():
        raise ValueError(f'The folder {destination.parent} must exist.')
    if any(folder in (destination.resolve(), *destination.resolve().parents) for folder in (ROOT, source)):
        raise ValueError('Choose a folder outside the factory and outside the site.')
    worker = stage.label(source)
    env = build.environment()
    effective = site_state.settings(source, env)
    preset = site_state.selected(source)
    problems = release_problems(site_state.readiness(source), effective, preset['pages'])
    if problems and not draft:
        raise ValueError('Content is not ready to hand over (use --draft to look at it anyway):\n  ' + '\n  '.join(problems))
    has_form = effective['contact_mode'] == 'inquiry'
    with tempfile.TemporaryDirectory(prefix='factory-package-') as temporary:
        plain, folder = Path(temporary) / 'plain', Path(temporary) / 'package'
        # Eject checks the content and proves the plain copy matches the checked build; this only changes its settings.
        ejected = subprocess.run([sys.executable, str(source / 'scripts/eject.py'), str(plain), *(['--draft'] if draft else [])],
                                 cwd=source, env=env, capture_output=True, text=True)
        if ejected.returncode:
            raise ValueError((ejected.stderr or ejected.stdout).strip().removeprefix('Cannot eject: ')[-3000:])
        site = folder / 'site'
        built = subprocess.run(['hugo', '--baseURL', f'https://{domain}/', '--destination', str(site)], cwd=plain, capture_output=True, text=True,
                               env={**env, 'HUGO_PARAMS_NOINDEX': str(draft).lower(), 'HUGO_PARAMS_FORMENABLED': str(has_form).lower()})
        if built.returncode:
            raise ValueError('The site does not build:\n' + (built.stdout + built.stderr).strip()[-1500:])
        finish(site)
        errors = check_site.check(site.resolve(), noindex=draft, contact_required=has_form)
        if errors:
            raise ValueError('The packaged pages failed their checks:\n  ' + '\n  '.join(errors))
        names = dict(name=preset['name'], domain=domain, worker=worker)
        spam_check = any('data-turnstile-key' in page.read_text() for page in site.rglob('*.html'))
        if not has_form:
            form = 'This site has no contact form. Skip this step.\n'
        elif effective['form_action']:
            form = f'The form sends to {effective["form_action"]}. Send a real test message and check that it arrives.\n'
        else:
            form = FORM_STEPS.format(turnstile=TURNSTILE_STEP.format(**names) if spam_check else '', **names)
        own_form = has_form and not effective['form_action']
        smoke = f'--form {"on" if has_form else "off"}' + ('' if own_form else ' --no-endpoint')
        (folder / 'worker.js').write_text(WORKER)
        # The factory's own endpoint: it knows the Worker email setting, which an older copy's may not.
        shutil.copy2(CONTACT, folder / 'contact.js')
        (folder / 'wrangler.toml').write_text(WRANGLER.format(name=worker, domain=domain))
        (folder / 'README.md').write_text(README.format(pages=page_list(site), **names))
        (folder / 'SETUP.md').write_text(SETUP.format(form=form, smoke=smoke, **names))
        (folder / '.gitignore').write_text('.DS_Store\n.wrangler/\nnode_modules/\n.dev.vars\n')
        # Cloudflare publishes with the Wrangler named here, or with the newest one when nothing names it.
        # ponytail: no lockfile, so Wrangler's own dependencies still float. Add one if a client's deploy ever breaks on that.
        version = new_site.factory_version()
        (folder / 'package.json').write_text(json.dumps(dict(
            name=worker, private=True, devDependencies=dict(wrangler=(ROOT / '.wrangler-version').read_text().strip()),
            made_from=version), indent=2) + '\n')
        shutil.copytree(folder, destination)
    if not draft:
        REGISTER.parent.mkdir(parents=True, exist_ok=True)
        REGISTER.write_text(json.dumps({**handed_over, domain: dict(
            name=preset['name'], packaged=date.today().isoformat(), folder=str(destination), site=str(source),
            contact_js=digest(CONTACT), **version)}, indent=2) + '\n')
    return destination


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ['--list']:
        try:
            list_packages()
        except ValueError as error:
            print(f'Cannot list: {error}', file=sys.stderr)
            return 1
        return 0
    parser = argparse.ArgumentParser(prog='./wf package', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('site', help='The finished site folder')
    parser.add_argument('destination', help='A new folder (its parent must exist)')
    parser.add_argument('--domain', required=True, help="The client's domain, such as example.com")
    parser.add_argument('--draft', action='store_true', help='Package unfinished content to look at; its pages stay out of search')
    args = parser.parse_args(argv)
    try:
        destination = package(args.site, args.destination, args.domain, args.draft)
    except (OSError, ValueError) as error:
        print(f'Cannot package: {error}', file=sys.stderr)
        return 1
    print(f'Packaged to {destination}. Nothing was uploaded, and the contact form is off.')
    print('Draft: do not hand this over. Its pages tell search engines to stay away.' if args.draft else f'Next: follow {destination}/SETUP.md.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
