#!/usr/bin/env python3
"""scripts/smoke.py against local stand-in servers: a healthy release, and the stale build it must catch."""
import contextlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import re
import sys
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import smoke  # noqa: E402
import wf  # noqa: E402

# The private triage report (./wf inbox triage) sits beside the guides on the owner's computer and never reaches Git.
GUIDES = [path for path in [*wf.ROOT.glob('*.md'), *wf.ROOT.glob('docs/**/*.md')] if not path.name.startswith('enquiries')]

SECURE = {'Content-Security-Policy': "default-src 'self'; frame-ancestors 'none'", 'Strict-Transport-Security': 'max-age=1',
          'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', 'Referrer-Policy': 'no-referrer',
          'Permissions-Policy': 'camera=()'}

def page(base, robots='', form=None):
    flag = f'<form data-enabled={form}></form>' if form else ''
    return f'<!doctype html><title>T</title><link rel=canonical href={base}/>{robots}<h1>Hi</h1>{flag}'

def serve(routes, fallback):
    """A server answering `routes` (path -> (status, headers, body)) and `fallback` for anything else."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, headers, body = routes.get(self.path, fallback)
            payload = body.replace('{base}', f'http://127.0.0.1:{self.server.server_address[1]}').encode()
            self.send_response(status)
            for key, value in headers.items():
                self.send_header(key, value)
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        def log_message(self, *args):
            pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f'http://127.0.0.1:{server.server_address[1]}'

def healthy(indexable=True, form='true'):
    robots = '' if indexable else '<meta name=robots content=noindex>'
    return {
        '/': (200, SECURE, page('{base}', robots)),
        '/contact/': (200, SECURE, page('{base}', robots, form)),
        '/__smoke-missing-page__/': (404, SECURE, '<meta name=robots content=noindex><h1>Not here</h1>'),
        '/.factory-build.json': (404, SECURE, ''),
        '/api/contact': (405, {}, '{}'),
        '/robots.txt': (200, {}, 'User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n'),
        '/sitemap.xml': (200, {}, '<urlset><url><loc>{base}/</loc></url></urlset>'),
    }

class SmokeTests(unittest.TestCase):
    def run_smoke(self, routes, fallback, *args):
        server, base = serve(routes, fallback)
        self.addCleanup(server.shutdown)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = smoke.main([base, *args])
        return code, out.getvalue()

    def test_a_healthy_production_release_passes(self):
        code, out = self.run_smoke(healthy(), (404, SECURE, ''), '--form', 'on')
        self.assertEqual(code, 0, out)
        self.assertNotIn('FAIL', out)

    def test_a_live_form_over_a_closed_endpoint_is_caught(self):
        routes = healthy()
        routes['/api/contact'] = (405, {'x-intake': 'closed'}, '{}')
        code, out = self.run_smoke(routes, (404, SECURE, ''), '--form', 'on')
        self.assertEqual(code, 1)
        self.assertIn('FAIL  the contact endpoint takes enquiries', out)
        routes['/api/contact'] = (405, {'x-intake': 'open'}, '{}')
        self.assertEqual(self.run_smoke(routes, (404, SECURE, ''), '--form', 'on')[0], 0)
        code, out = self.run_smoke(routes, (404, SECURE, ''), '--form', 'off')
        self.assertIn('FAIL  the contact endpoint is closed, like the form', out)

    def test_a_healthy_preview_passes_only_as_a_preview(self):
        routes = healthy(indexable=False, form='false')
        code, out = self.run_smoke(routes, (404, SECURE, ''), '--noindex', '--form', 'off')
        self.assertEqual(code, 0, out)
        code, out = self.run_smoke(routes, (404, SECURE, ''), '--form', 'off')
        self.assertEqual(code, 1, 'a noindex page is wrong for production')
        self.assertIn('FAIL  search engines allowed in', out)

    def test_a_preview_may_keep_the_placeholder_domain_but_production_may_not(self):
        # preview.yml builds without the real base URL, so its canonical is example.invalid by design.
        routes = healthy(indexable=False, form='false')
        routes['/'] = (200, SECURE, page('https://example.invalid', '<meta name=robots content=noindex>'))
        code, out = self.run_smoke(routes, (404, SECURE, ''), '--noindex', '--form', 'off')
        self.assertEqual(code, 0, out)
        code, out = self.run_smoke(routes, (404, SECURE, ''), '--form', 'off')
        self.assertIn('FAIL  canonical is this site', out)
        self.assertIn('FAIL  no placeholder domain', out)

    def test_the_stale_build_that_fell_back_to_the_home_page_is_caught(self):
        # What 258webco.com served on 2026-09-29: an old build, every address answers 200, no security
        # headers, no endpoint, the placeholder domain, and a contact form switched off.
        home = (200, {}, page('https://example.invalid', '', 'false') + '<p>To be confirmed</p>')
        code, out = self.run_smoke({'/robots.txt': (200, {}, 'User-agent: *\nDisallow: /\n')}, home, '--form', 'on')
        self.assertEqual(code, 1)
        for expected in ('canonical is this site', 'no placeholder domain', 'security headers present',
                         'an unknown address answers 404', 'the build inventory is not public',
                         'the contact endpoint is the current one', 'contact form is switched on', 'robots.txt allows crawling'):
            self.assertIn(f'FAIL  {expected}', out)

    def test_no_endpoint_skips_only_that_check(self):
        routes = healthy()
        routes['/api/contact'] = (404, {}, '')
        code, _ = self.run_smoke(routes, (404, SECURE, ''), '--form', 'on')
        self.assertEqual(code, 1)
        code, out = self.run_smoke(routes, (404, SECURE, ''), '--form', 'on', '--no-endpoint')
        self.assertEqual(code, 0, out)

def routed(path, rule):
    """Cloudflare's documented _routes.json matching: * matches anything, across slashes; "/x/*" also matches "/x"."""
    if rule.endswith('/*') and path == rule[:-2]:
        return True
    return re.fullmatch('.*'.join(re.escape(part) for part in rule.split('*')), path) is not None

class RoutesTests(unittest.TestCase):
    """static/_routes.json runs Functions only for the endpoint and the dotfiles the middleware hides.
    Cloudflare applies it on deploy; the preview workflow's smoke check proves the dotfile rule there."""
    routes = json.loads((Path(__file__).resolve().parents[1] / 'static/_routes.json').read_text())

    def runs_function(self, path):
        return (any(routed(path, rule) for rule in self.routes['include'])
                and not any(routed(path, rule) for rule in self.routes['exclude']))

    def test_limits(self):
        rules = self.routes['include'] + self.routes['exclude']
        self.assertEqual(self.routes['version'], 1)
        self.assertTrue(self.routes['include'], 'at least one include rule')
        self.assertLessEqual(len(rules), 100)
        self.assertTrue(all(len(rule) <= 100 for rule in rules))

    def test_endpoint_and_private_files_reach_the_function(self):
        for path in ('/api/contact', '/.factory-build.json', '/.factory-receipt.json', '/.env', '/.git/config'):
            self.assertTrue(self.runs_function(path), path)

    def test_every_function_file_is_routed(self):
        functions = Path(__file__).resolve().parents[1] / 'functions'
        for file in functions.rglob('*.js'):
            if file.name == '_middleware.js':
                continue
            path = '/' + re.sub(r'\[[^/]+\]', 'x', file.relative_to(functions).with_suffix('').as_posix())
            self.assertTrue(self.runs_function(path), f'{file.name} answers {path}; add it to static/_routes.json include')

    def test_pages_and_assets_skip_it(self):
        for path in ('/', '/contact/', '/contact/received/', '/css/main.css', '/fonts/inter-latin-variable.woff2',
                     '/factory-release.json', '/.well-known/security.txt', '/apiary/', '/a/.hidden'):
            self.assertFalse(self.runs_function(path), path)

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((ROOT / '.github/workflows').glob('*.yml'))

class WorkflowTests(unittest.TestCase):
    def test_actions_are_pinned_to_commits(self):
        """The deploy workflows hold the Cloudflare token, so each action is an exact commit, not a movable tag."""
        for workflow in (Path(__file__).resolve().parents[1] / '.github/workflows').glob('*.yml'):
            for line in workflow.read_text().splitlines():
                if line.strip().startswith(('uses:', '- uses:')):
                    self.assertRegex(line, r'uses: [\w.-]+/[\w./-]+@[0-9a-f]{40} # v\d', f'{workflow.name}: {line.strip()}')

    def test_no_checkout_leaves_its_token_behind(self):
        # The builds after it run npm packages. None of them needs the repository token, and one release job could write with it.
        import new_site
        for name, text in [*((f.name, f.read_text()) for f in WORKFLOWS), ('a client copy', new_site.CLIENT_CI)]:
            steps = re.split(r'(?m)^ {6}- ', text)
            checkouts = [s for s in steps if 'actions/checkout@' in s or '{checkout}' in s]
            self.assertTrue(checkouts, name)
            for step in checkouts:
                self.assertIn('persist-credentials: false', step, name)

    def test_hugo_comes_from_the_checked_download(self):
        # scripts/setup.py compares each download with a recorded SHA-256. An action that fetches Hugo does not say what it checked.
        for workflow in WORKFLOWS:
            text = workflow.read_text()
            self.assertNotRegex(text, r'(?i)uses: .*hugo', workflow.name)
            self.assertEqual(text.count('uses: actions/checkout@'), text.count('run: python3 scripts/setup.py'), f'{workflow.name}: every job installs the pinned tools')

    def test_every_wrangler_pin_is_the_same_one(self):
        pin = (ROOT / '.wrangler-version').read_text().strip()
        self.assertRegex(pin, r'^\d+\.\d+\.\d+$')
        self.assertEqual(json.loads((ROOT / 'package.json').read_text())['devDependencies']['wrangler'], pin)
        locked = json.loads((ROOT / 'package-lock.json').read_text())['packages']['node_modules/wrangler']
        self.assertEqual(locked['version'], pin)
        self.assertRegex(locked['integrity'], r'^sha512-')
        for workflow in WORKFLOWS:
            text = workflow.read_text()
            self.assertEqual(set(re.findall(r'wranglerVersion: "([^"]+)"', text)), {pin}, workflow.name)
            self.assertIn('npm ci', text, f'{workflow.name}: the locked copy is installed before Cloudflare gets a token')
        for script in sorted((ROOT / 'scripts').glob('*')):
            if script.suffix in ('.py', '.sh', '.cjs', '.mjs') and script.name != Path(__file__).name:
                self.assertNotIn(pin, script.read_text(), f'{script.name} should read .wrangler-version')

class PublicFilesTests(unittest.TestCase):
    def test_no_guide_or_setting_holds_a_personal_address(self):
        # This repository is public and its setup steps ask for an address. The message gives line numbers, never the address.
        webmail = re.compile(r'(?i)[\w.%+-]+@(gmail|googlemail|outlook|hotmail|live|yahoo|icloud|me|proton|protonmail|aol)\.(com|me)\b')
        for path in [*GUIDES, ROOT / 'wrangler.toml']:
            lines = [n for n, line in enumerate(path.read_text().splitlines(), 1) if webmail.search(line)]
            self.assertEqual(lines, [], f'{path.relative_to(ROOT)}: use you@example.com')

class DocsTests(unittest.TestCase):
    """Guides drift when files move. These fail when a link, a script, a command or a pointer from code stops being true."""
    GUIDES = GUIDES
    # Dated records keep the names of their day.
    LIVE = [path for path in GUIDES if not re.search(r'CHANGELOG|project-review|remediation-\d|/archive/|/superpowers/', path.as_posix())]

    @staticmethod
    def prose(path):
        return re.sub(r'(?ms)^ *```.*?^ *```|`[^`\n]*`', '', path.read_text())

    @staticmethod
    def anchors(path):
        headings = re.findall(r'(?m)^#+ (.+)$', re.sub(r'(?ms)^ *```.*?^ *```', '', path.read_text()))
        return {re.sub(r'[^\w\- ]', '', re.sub(r'\]\([^)]*\)', '', heading).strip().lower()).replace(' ', '-') for heading in headings}

    def test_every_link_between_guides_opens(self):
        broken = []
        for path in self.GUIDES:
            for target in re.findall(r'\]\(([^)\s]+)\)', self.prose(path)):
                if re.match(r'(https?|mailto|tel):', target):
                    continue
                name, _, anchor = target.partition('#')
                linked = (path.parent / name).resolve() if name else path
                # An absolute path opens on one computer only, so it counts as broken even when the file is there.
                if name.startswith('/') or ROOT not in linked.parents or not linked.exists() or (
                        anchor and linked.suffix == '.md' and anchor not in self.anchors(linked)):
                    broken.append(f'{path.relative_to(ROOT)} -> {target}')
        self.assertEqual(broken, [])

    def test_guides_name_real_scripts_and_commands(self):
        missing = set()
        for path in self.LIVE:
            text, name = path.read_text(), path.relative_to(ROOT)
            missing |= {f'{name}: {script}' for script in re.findall(r'\bscripts/[\w-]+\.(?:py|sh|cjs|mjs)\b', text) if not (ROOT / script).is_file()}
            missing |= {f'{name}: ./wf {command}' for command in re.findall(r'\./wf ([a-z][a-z-]*)', text) if command not in wf.COMMANDS}
        self.assertEqual(sorted(missing), [])
        guide = (ROOT / 'docs/operator-guide.md').read_text()
        self.assertEqual([command for command in wf.COMMANDS if f'./wf {command}' not in guide], [], 'missing from the operator guide')

    def test_code_points_at_guides_that_exist(self):
        for name in ('wrangler.toml', 'scripts/package.py', 'scripts/stage.py', 'scripts/mcp_server.py'):
            # docs/plan-review.md is made inside a client copy, not here.
            for guide in set(re.findall(r'docs/[\w/-]+\.md', (ROOT / name).read_text())) - {'docs/plan-review.md'}:
                self.assertTrue((ROOT / guide).is_file(), f'{name} names {guide}')

    def test_claude_md_only_points_at_agents_md(self):
        # GitNexus writes its block into both files unless .gitnexusrc says not to. Every session then reads it twice.
        self.assertEqual((ROOT / 'CLAUDE.md').read_text().strip(), '@AGENTS.md')

class SpamCheckTests(unittest.TestCase):
    def test_the_page_and_the_endpoint_name_the_same_action(self):
        # The endpoint refuses a check solved for another action. Renaming it on one side alone would refuse every real visitor.
        page = re.search(r"\baction: '([\w-]+)'", (ROOT / 'assets/js/contact.js').read_text()).group(1)
        self.assertIn(f"result.action === '{page}'", (ROOT / 'functions/api/contact.js').read_text())

class HeaderTests(unittest.TestCase):
    def test_https_only_covers_this_address_and_not_every_subdomain(self):
        # A client's domain can have an older http-only subdomain. With includeSubDomains it would stop working for a year.
        rule = re.search(r'Strict-Transport-Security: (.*)', (ROOT / 'static/_headers').read_text()).group(1)
        self.assertEqual(rule.strip(), 'max-age=31536000')

if __name__ == '__main__':
    unittest.main()
