#!/usr/bin/env python3
"""./wf package: a finished site as a folder the client owns and edits. Local copies only; nothing is published."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build  # noqa: E402
import mcp_server  # noqa: E402
import new_site  # noqa: E402
import wf  # noqa: E402


def run(*args, cwd=ROOT):
    return subprocess.run([sys.executable, *map(str, args)], cwd=cwd, env=build.environment(), capture_output=True, text=True)


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix='factory-package-')
        cls.addClassCleanup(folder.cleanup)
        cls.tmp = Path(folder.name)
        cls.client = new_site.create(cls.tmp / 'client', 'Package Co', 'construction')  # a preset with photos
        cls.out = cls.tmp / 'drop-in'
        cls.result = run(ROOT / 'scripts/package.py', cls.client, cls.out, '--domain', 'package.example', '--draft')

    def setUp(self):
        self.assertEqual(self.result.returncode, 0, self.result.stdout + self.result.stderr)

    def pages(self):
        return {p.relative_to(self.out / 'site').as_posix(): p.read_text() for p in (self.out / 'site').rglob('*.html')}

    def test_pages_are_readable_and_use_the_client_domain(self):
        home = self.pages()['index.html']
        self.assertGreater(len(home.splitlines()), 100)
        self.assertNotRegex(home, r'\n[ \t]*\n', 'template gaps are closed up')
        self.assertIn('<link rel="canonical" href="https://package.example/">', home)
        data = re.search(r'<script type="application/ld\+json">(.*?)</script>', home, re.S).group(1)
        self.assertEqual(json.loads(data)['name'], 'Package Co')
        self.assertGreater(len(data.splitlines()), 4)

    def test_hand_edits_cannot_break_styles_or_leave_old_photos_showing(self):
        for name, page in self.pages().items():
            self.assertNotIn('integrity=', page, name)
            for link in re.findall(r'(?:href|src)="(/(?:css|js)/[^"]+)"', page):
                self.assertTrue((self.out / 'site' / link[1:]).is_file(), f'{name}: {link}')
        self.assertTrue((self.out / 'site/css/main.css').is_file(), 'plain names, not fingerprints')
        headers = (self.out / 'site/_headers').read_text()
        self.assertNotIn('immutable', headers)
        self.assertIn("default-src 'self'", headers)

    def test_each_photo_is_one_file_a_client_can_swap(self):
        pages = ''.join(self.pages().values())
        self.assertIn('<img', pages)
        self.assertNotRegex(pages, r'srcset=|sizes=|<source')
        styles = (self.out / 'site/css/main.css').read_text()
        for path in (self.out / 'site/images').rglob('*_hu_*'):
            self.assertIn(path.name, pages + styles, 'smaller copies nothing shows are left out')

    def test_picture_markup_keeps_the_largest_photo(self):
        import package
        page = package.tidy('<picture>\n<source type="image/webp" srcset="/images/a_1.webp 560w, /images/a_2.webp 1120w" sizes="100vw">\n'
                            '<img src="/images/a_3.jpg" width="560" height="400" alt="Porch"></picture>')
        self.assertIn('<img src="/images/a_2.webp" width="560" height="400" alt="Porch">', page)
        self.assertNotIn('source', page)

    def test_form_is_built_in_but_refuses_until_setup(self):
        self.assertRegex(self.pages()['contact/index.html'], r'action="/api/contact"')
        text = (self.out / 'wrangler.toml').read_text()
        config = tomllib.loads(text)
        self.assertEqual(config['name'], tomllib.loads((self.client / 'wrangler.toml').read_text())['name'])
        self.assertEqual(config['vars']['ENQUIRY_ENABLED'], 'false')
        self.assertEqual(config['kv_namespaces'], [{'binding': 'ENQUIRY'}], 'the client account makes its own store')
        self.assertEqual(config['assets']['run_worker_first'], ['/api/*'])
        self.assertNotIn('routes', config, 'the domain is attached on purpose, not on the first deploy')
        # The form's own error lines are kept. Cloudflare's record of each request is not: it holds the visitor's IP address.
        self.assertEqual(config['observability'], {'logs': {'enabled': True, 'invocation_logs': False}})
        ready = re.sub(r'(?m)^#: ?', '', text)  # every optional line, switched on
        config = tomllib.loads(ready)
        self.assertEqual(set(config['observability']), {'logs'}, 'switching a line on does not move another setting')
        self.assertEqual(config['routes'], [{'pattern': 'package.example', 'custom_domain': True}])
        self.assertEqual(config['send_email'][0]['name'], 'EMAIL')
        self.assertEqual(config['vars']['EMAIL_FROM'], 'website@forms.package.example')
        self.assertEqual((self.out / 'contact.js').read_bytes(), (ROOT / 'functions/api/contact.js').read_bytes())

    def test_nothing_from_the_factory_leaks(self):
        names = {p.relative_to(self.out).as_posix() for p in self.out.rglob('*') if p.is_file()}
        self.assertEqual({n for n in names if '/' not in n},
                         {'README.md', 'SETUP.md', 'worker.js', 'contact.js', 'wrangler.toml', 'package.json', '.gitignore'})
        self.assertFalse([n for n in names if 'factory' in n or n.endswith('_routes.json')])
        everything = ''.join(p.read_text(errors='ignore') for p in self.out.rglob('*') if p.is_file())
        master = tomllib.loads((ROOT / 'wrangler.toml').read_text())
        self.assertNotIn(master['kv_namespaces'][0]['id'], everything)
        self.assertNotIn(str(self.client), everything)

    def test_the_publishing_tool_is_pinned_and_the_folder_says_what_made_it(self):
        # Cloudflare runs the Wrangler named here. Without it, every client publishes with whatever is newest that day.
        made = json.loads((self.out / 'package.json').read_text())
        self.assertEqual(made['devDependencies'], {'wrangler': (ROOT / '.wrangler-version').read_text().strip()})
        self.assertIs(made['private'], True)
        self.assertEqual(made['made_from']['factory_commit'], new_site.factory_version()['factory_commit'])
        self.assertIn('factory_dirty', made['made_from'])
        self.assertIn('`package.json`', (self.out / 'README.md').read_text().split('## Leave these alone')[1])

    def test_editing_guide_lists_every_page(self):
        guide = (self.out / 'README.md').read_text()
        for name in self.pages():
            self.assertIn(f'(site/{name})', guide)

    def test_editing_guide_says_where_to_get_help(self):
        self.assertIn('(https://258webco.com/contact/)', (self.out / 'README.md').read_text())

    def test_draft_stays_out_of_search(self):
        self.assertIn('Draft', self.result.stdout)
        for name, page in self.pages().items():
            self.assertIn('content="noindex"', page, name)

    def test_unfinished_site_bad_domain_and_existing_folder_are_refused(self):
        out = self.tmp / 'refused'
        unfinished = run(ROOT / 'scripts/package.py', self.client, out, '--domain', 'package.example')
        self.assertEqual(unfinished.returncode, 1)
        self.assertIn('Content is not ready', unfinished.stderr)
        for domain in ('https://package.example/', 'package', 'a b.example'):
            bad = run(ROOT / 'scripts/package.py', self.client, out, '--domain', domain, '--draft')
            self.assertEqual(bad.returncode, 1, domain)
            self.assertIn('domain', bad.stderr)
        self.assertFalse(out.exists())
        taken = run(ROOT / 'scripts/package.py', self.client, self.out, '--domain', 'package.example', '--draft')
        self.assertIn('already exists', taken.stderr)
        self.assertTrue((self.out / 'README.md').is_file(), 'a refused run leaves the earlier folder alone')

    def test_wf_runs_it(self):
        self.assertIn('package', wf.COMMANDS)
        self.assertIn('--domain', run(ROOT / 'scripts/wf.py', 'package').stderr)
        self.assertFalse((self.client / 'scripts/package.py').exists(), 'clients never need this command')


class ReleaseGateTests(unittest.TestCase):
    def test_release_needs_review_and_a_privacy_page(self):
        import package
        state = dict(content_review_current=False)
        problems = package.release_problems(state, dict(contact_mode='inquiry'), {'home': {}})
        self.assertEqual(len(problems), 2)
        self.assertEqual(package.release_problems(dict(content_review_current=True), dict(contact_mode='email'), {'home': {}}), [])


class BusinessDetailTests(unittest.TestCase):
    """Street address, postcode, opening hours and profiles reach the search-engine details only when given."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='factory-details-')
        self.addCleanup(folder.cleanup)
        self.client = new_site.create(Path(folder.name) / 'client', 'Detail Co', 'contractor')

    def details(self):
        result = run(self.client / 'scripts/build.py', cwd=self.client)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        home = (self.client / 'public/index.html').read_text()
        return json.loads(re.search(r'<script type="?application/ld\+json"?>(.*?)</script>', home, re.S).group(1))

    def test_confirmed_details_are_published(self):
        with patch('builtins.print'):
            wf.write_facts(self.client, dict(street='1 Main St', locality='Bentonville', region='AR', postcode='72712', country='US',
                                             opening_hours='Mo-Fr 08:00-17:00, Sa 09:00-12:00',
                                             profiles='https://www.facebook.com/detail https://www.instagram.com/detail'))
        data = self.details()
        self.assertEqual(data['address'], {'@type': 'PostalAddress', 'streetAddress': '1 Main St', 'addressLocality': 'Bentonville',
                                           'addressRegion': 'AR', 'postalCode': '72712', 'addressCountry': 'US'})
        week, saturday = data['openingHoursSpecification']
        self.assertEqual(week['dayOfWeek'], ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'])
        self.assertEqual((week['opens'], week['closes']), ('08:00', '17:00'))
        self.assertEqual(saturday['dayOfWeek'], ['Saturday'])
        self.assertEqual(data['sameAs'], ['https://www.facebook.com/detail', 'https://www.instagram.com/detail'])

    def test_unknown_details_are_left_out(self):
        self.assertFalse({'address', 'openingHoursSpecification', 'sameAs'} & set(self.details()))

    def test_unusable_details_change_nothing(self):
        site = self.client / 'data/site.yaml'
        before = site.read_text()
        for bad in (dict(opening_hours='Mon to Fri 8-5'), dict(opening_hours='Mo-Fr 08:00-25:00'), dict(profiles='facebook.com/detail')):
            with self.assertRaises(ValueError):
                wf.write_facts(self.client, bad)
        self.assertEqual(site.read_text(), before)

    def test_a_typo_is_asked_again_instead_of_losing_the_answers(self):
        given = {'Opening hours for Google': iter(['8 to 5', 'Mo-Fr 08:00-17:00']), 'Town or city': iter(['Bentonville'])}
        with patch('builtins.print'):
            wf.facts(self.client, ask=lambda q: next((next(a) for start, a in given.items() if q.strip().startswith(start)), ''))
        saved = (self.client / 'data/site.yaml').read_text()
        self.assertIn('"opening_hours": "Mo-Fr 08:00-17:00"', saved)
        self.assertIn('"locality": "Bentonville"', saved)

    def test_the_assistant_tool_takes_the_same_facts(self):
        self.assertEqual(set(mcp_server.FACTS['properties']), {key for key, _ in wf.FACTS} | set(wf.MAPPED))


if __name__ == '__main__':
    unittest.main()
