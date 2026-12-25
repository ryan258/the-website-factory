#!/usr/bin/env python3
"""Check generated HTML, metadata, local references, and compressed asset budgets."""

import argparse
import gzip
import re
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from factory import contact_link_error  # noqa: E402


def noindex_expected():
    """Search-engine visibility is a deliberate release setting, not a template edit."""
    from site_state import settings

    return settings(ROOT)['noindex']


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.h1 = 0
        self.title = ''
        self.in_title = False
        self.meta = {}
        self.canonical = ''
        self.refs = []
        self.ids = []
        self.loads = []
        self.fonts = []
        self.media = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'h1':
            self.h1 += 1
        if tag == 'title':
            self.in_title = True
        if 'id' in a:
            self.ids.append(a['id'])
        if tag == 'meta':
            self.meta[a.get('name', '')] = a.get('content', '')
            if a.get('property'):
                self.meta[a['property']] = a.get('content', '')
            if a.get('name', '') in ('twitter:image',) or a.get('property', '') in ('og:image',):
                self.media.append(a.get('content', ''))
        if tag == 'link' and a.get('rel') == 'canonical':
            self.canonical = a.get('href', '')
        if tag == 'a' and a.get('href'):
            self.refs.append(a['href'])
        if tag in ('img', 'script') and a.get('src'):
            self.refs.append(a['src'])
            self.loads.append(a['src'])
        if tag == 'link' and a.get('rel') in ('stylesheet', 'preload', 'icon', 'apple-touch-icon'):
            self.refs.append(a.get('href', ''))
            self.loads.append(a.get('href', ''))
        if tag == 'link' and a.get('rel') == 'preload' and a.get('as') == 'font':
            self.fonts.append(a.get('href', ''))
        if tag in ('img', 'source') and a.get('srcset'):
            self.loads += [c.split()[0] for c in a['srcset'].split(',') if c.strip()]

    def handle_endtag(self, tag):
        if tag == 'title':
            self.in_title = False

    def handle_data(self, value):
        if self.in_title:
            self.title += value


def _unique(references):
    """One entry per reference, anchor-checked if any occurrence was a link."""
    seen = {}
    for ref, anchored in references:
        seen[ref] = seen.get(ref, False) or anchored
    return list(seen.items())


def joined_headers(path):
    """Cloudflare joins a header set in /* with the same header in a narrower block, so the browser gets
    both values (two Cache-Control max-ages, two policies). The narrower block must drop it first with "! Name"."""
    errors, sitewide, block, dropped = [], set(), None, set()
    for line in path.read_text().splitlines() if path.is_file() else []:
        text = line.strip()
        if text and not line[0].isspace():
            block, dropped = text, set()
        elif text.startswith('!'):
            dropped.add(text[1:].strip().lower())
        elif ':' in text:
            name = text.split(':', 1)[0].strip().lower()
            if block == '/*':
                sitewide.add(name)
            elif name in sitewide and name not in dropped:
                errors.append(f'_headers: {block} sets {name} on top of the /* value; put "! {name}" first in that block')
    return errors


# layouts/partials/head.html hides these from search in every build: the error page and the thank-you page.
NEVER_INDEXED = ('404.html', 'contact/received/index.html')


def check(output, noindex=None, contact_required=None):
    output = Path(output).resolve()
    noindex = noindex_expected() if noindex is None else noindex
    if contact_required is None:
        from site_state import settings

        contact_required = settings(ROOT)['contact_mode'] == 'inquiry'
    errors = []
    pages = {}
    for file in output.rglob('*.html'):
        p = Page()
        p.feed(file.read_text())
        pages[file.resolve()] = p
    if not pages:
        return ['No generated HTML found. Run scripts/build.py first.']
    for field in ('title', 'canonical'):
        values = [getattr(p, field) for p in pages.values()]
        if len(set(values)) != len(values) or not all(values):
            errors.append(f'{field}: empty or duplicate values')
    descriptions = [p.meta.get('description', '') for p in pages.values()]
    if not all(descriptions) or len(set(descriptions)) != len(descriptions):
        errors.append('Descriptions: empty or duplicate values')
    placeholder = [
        p.canonical for p in pages.values() if (urlparse(p.canonical).hostname or '').endswith('example.invalid')
    ]
    if not noindex and placeholder:
        errors.append(
            f'Indexable build still uses the placeholder domain: {placeholder[0]}. Build with --base-url set to the real domain.'
        )
    error_page = output / '404.html'
    if not error_page.is_file():
        errors.append(
            'No 404.html in the build root; unknown routes would fall back to the home page instead of an error'
        )
    elif pages.get(error_page.resolve()) and pages[error_page.resolve()].meta.get('robots') != 'noindex':
        errors.append('404.html: the error page must be noindex whatever the release indexing setting')
    if not noindex and contact_required:
        # Hugo's minifier drops the quotes ("data-enabled=true"), so accept both spellings; matching only
        # the quoted one reported "no usable enquiry path" for every build whose form was switched on.
        has_active_form = any(
            '<form' in text and re.search(r'data-enabled=["\']?true\b', text)
            for text in (file.read_text() for file in pages)
        )
        has_alternative_contact = any(
            ref.startswith(('mailto:', 'tel:'))
            and 'example.invalid' not in ref
            and not contact_link_error(unquote(ref))
            for p in pages.values()
            for ref in p.refs
        )
        if not has_active_form and not has_alternative_contact:
            errors.append(
                'Indexable build has no usable enquiry path: contact form is disabled and no alternative email or phone link is provided'
            )
    for file, p in pages.items():
        label = str(file.relative_to(output))
        # Unconfirmed facts are marked "To be confirmed" (scripts/from_plan.py, draft_plan.py); a public release must not show one.
        if not noindex:
            found = re.search(r'(?i)to be confirmed|lorem ipsum', file.read_text())
            if found:
                errors.append(
                    f'{label}: placeholder text "{found.group(0)}" in an indexable build; replace it with a confirmed fact'
                )
        if p.h1 != 1:
            errors.append(f'{label}: expected one H1')
        if len(p.title) >= 60:
            errors.append(
                f'{label}: title must be under 60 characters (a long business name can set short_name in data/site.yaml for titles)'
            )
        if len(p.meta.get('description', '')) >= 155:
            errors.append(f'{label}: description must be under 155 characters')
        if noindex and p.meta.get('robots') != 'noindex':
            errors.append(f'{label}: noindex missing')
        if not noindex and p.meta.get('robots') == 'noindex' and label not in NEVER_INDEXED:
            errors.append(f'{label}: noindex present in an indexable build')
        if len(set(p.ids)) != len(p.ids):
            errors.append(f'{label}: duplicate IDs')
        base = urlparse(p.canonical)
        # The CSP in static/_headers allows only this site's own files; catch any other origin here.
        for ref in p.loads:
            u = urlparse(ref)
            if (u.scheme or u.netloc) and u.netloc != base.netloc:
                errors.append(f'{label}: loads a file from another site: {ref}')
        rel = file.relative_to(output).as_posix()
        suffix = '/' if rel == 'index.html' else '/' + rel.removesuffix('index.html')
        prefix = base.path[: -len(suffix)] if base.path.endswith(suffix) else ''
        # Fonts load before text renders; keep the preloaded total small (a pairing is about 71 KB).
        font_files = [output / unquote(urlparse(f).path).removeprefix(prefix).lstrip('/') for f in p.fonts]
        font_bytes = sum(f.stat().st_size for f in font_files if f.is_file())
        if font_bytes > 90000:
            errors.append(f'{label}: preloaded fonts total {font_bytes} bytes; keep them under 90000')
        # Everything the page depends on, not only its links: responsive sources, social images
        # and same-origin absolute URLs are all things a release breaks by going missing.
        # `anchored` marks the ones whose #fragment names a real element.
        references = [(ref, True) for ref in p.refs] + [(ref, False) for ref in p.loads + p.media]
        for ref, anchored in _unique(references):
            # Hugo swaps a URL it considers unsafe for this marker instead of failing the build.
            if 'ZgotmplZ' in ref:
                errors.append(
                    f'{label}: a link was replaced as unsafe ({ref}); mark it with safeURL only after validating it'
                )
                continue
            if ref.startswith(('mailto:', 'tel:')):
                problem = contact_link_error(unquote(ref))
                if problem:
                    errors.append(f'{label}: {problem}')
                continue
            u = urlparse(ref)
            if u.scheme in ('data', 'javascript'):
                continue
            if u.netloc and u.netloc != base.netloc:
                continue  # another origin; reported above
            path = unquote(u.path)
            if u.netloc and not path:
                continue
            if path.startswith('/'):
                if prefix and not path.startswith(prefix + '/'):
                    errors.append(f'{label}: reference escapes base path: {ref}')
                    continue
                if prefix:
                    path = path[len(prefix) :]
                target = (output / path.lstrip('/')).resolve()
            elif path:
                target = (file.parent / path).resolve()
            else:
                target = file
            if target.is_dir():
                target = target / 'index.html'
            if not target.exists():
                errors.append(f'{label}: missing {ref}')
            elif anchored and u.fragment and target in pages and unquote(u.fragment) not in pages[target].ids:
                errors.append(f'{label}: missing anchor {ref}')
    # A stylesheet's own url() targets are part of the release. Site-absolute ones carry the base
    # path when the site is published under a subdirectory, so strip it the same way pages do.
    home = pages.get((output / 'index.html').resolve())
    home_url = urlparse(home.canonical) if home else urlparse('')
    site_prefix = home_url.path.rstrip('/')
    site_netloc = home_url.netloc
    for sheet in output.rglob('*.css'):
        css = sheet.read_text()
        for found in re.findall(r'url\(([^)]*)\)', css) + re.findall(r'@import\s+([\'"][^\'"]*[\'"])', css):
            ref = found.strip().strip('\'"')
            u = urlparse(ref)
            # A stylesheet's font or image from another origin is blocked by the CSP, so it breaks silently.
            if u.netloc and u.netloc != site_netloc:
                errors.append(f'{sheet.relative_to(output)}: loads a file from another site: {ref}')
                continue
            if u.scheme in ('data', 'javascript') or u.netloc or not u.path:
                continue
            path = unquote(u.path)
            if path.startswith('/'):
                if site_prefix and path.startswith(site_prefix + '/'):
                    path = path[len(site_prefix) :]
                target = (output / path.lstrip('/')).resolve()
            else:
                target = (sheet.parent / path).resolve()
            if not target.exists():
                errors.append(f'{sheet.relative_to(output)}: missing {ref}')
    errors += joined_headers(output / '_headers')
    for directory, extension, budget in [('css', 'css', 20000), ('js', 'js', 5000)]:
        # The internal editor's structured fields, undo/redo and file saving have a
        # 15 KB gzip budget. Public-site bundles retain their 5 KB limit.
        for asset in (output / directory).glob('*.' + extension):
            limit = (
                15000
                if directory == 'js'
                and asset.name.startswith('workflow.')
                and (output / 'site-kit/index.html').exists()
                else budget
            )
            if len(gzip.compress(asset.read_bytes())) >= limit:
                errors.append(f'{directory}/{asset.name}: compressed bundle exceeds {limit} bytes')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', default=str(ROOT / 'public'))
    parser.add_argument(
        '--json', action='store_true', help='Print a machine-readable result with an error code per problem'
    )
    args = parser.parse_args()
    errors = check(Path(args.output).resolve())
    if args.json:
        from report import emit

        return emit(errors, output=args.output, noindex=noindex_expected())
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(
        f'Static checks passed: unique metadata, H1, robots ({"noindex" if noindex_expected() else "indexable"}), references, anchors, and compressed CSS/JS budgets.'
    )
    return 0


if __name__ == '__main__':
    sys.exit(main())
