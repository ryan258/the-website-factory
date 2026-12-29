#!/usr/bin/env python3
"""'Ready' means ready: the 2026-12-21 review's Phase 1 gaps. Local copies only; nothing is published."""
import contextlib
import io
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build  # noqa: E402
import claims  # noqa: E402
import factory  # noqa: E402
import new_site  # noqa: E402
import package  # noqa: E402
import site_state  # noqa: E402
import stage  # noqa: E402
import upgrade  # noqa: E402
import verify  # noqa: E402
import wf  # noqa: E402

FORM_BUSINESSES = [p for p in new_site.available_presets()
                   if json.loads((ROOT / f'data/presets/{p}.json').read_text()).get('site_type') != 'creator']


class CopyCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='factory-ready-')
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)

    def copy(self, preset='contractor', name='Ready Co', folder='client'):
        root = new_site.create(self.tmp / folder, name, preset)
        return root, root / f'data/presets/{preset}.json'

    def build(self, root, *args, **env):
        return subprocess.run([sys.executable, str(root / 'scripts/build.py'), *args], cwd=root,
                              env={**build.environment(), **env}, capture_output=True, text=True)

    def wf(self, root, *args):
        return subprocess.run([sys.executable, str(root / 'scripts/wf.py'), *args], cwd=root,
                              env=build.environment(), capture_output=True, text=True)

    def finish(self, root, path):
        """Replace every placeholder, so only unchanged sample wording is left."""
        def fill(value):
            if isinstance(value, dict):
                return {k: fill(v) for k, v in value.items()}
            if isinstance(value, list):
                return [fill(v) for v in value]
            return 'Settled wording' if isinstance(value, str) and re.search(r'(?i)to be confirmed|awaiting|example\.invalid', value) else value
        path.write_text(json.dumps(fill(json.loads(path.read_text()))))
        with patch('builtins.print'):
            wf.write_facts(root, {'email': 'owner@ready.test'})
        site = root / 'data/site.yaml'
        site.write_text(re.sub(r'(?i)[^"]*(?:to be confirmed|awaiting (?:confirmation|review)|example\.invalid)[^"]*', 'Settled', site.read_text()))

    def approve(self, root, path):
        """After finish(): real words where the sample calls itself fictional, a build, and the owner's approval."""
        count = itertools.count()
        def rewrite(value):
            if isinstance(value, dict):
                return {k: rewrite(v) for k, v in value.items()}
            if isinstance(value, list):
                return [rewrite(v) for v in value]
            return f'Real wording {next(count)}' if isinstance(value, str) and site_state.FICTIONAL.search(value) else value
        preset = json.loads(path.read_text())
        preset['approved_claims'] = [f['text'] for f in claims.find(preset, root=root)]
        preset['sections'], preset['pages'] = rewrite(preset['sections']), rewrite(preset['pages'])
        path.write_text(json.dumps(preset))
        built = self.build(root)
        self.assertEqual(built.returncode, 0, built.stderr)
        kept = self.wf(root, 'approve', '--by', 'Owner', '--keep-sample-text')
        self.assertEqual(kept.returncode, 0, kept.stderr)


class SampleCopyTests(CopyCase):
    def test_unchanged_sample_copy_is_not_ready(self):
        root, path = self.copy()
        self.finish(root, path)
        state = site_state.readiness(root)
        self.assertTrue(state['samples'], 'the preset wording is still there word for word')
        self.assertTrue(set(state['samples']) <= set(state['placeholders']), 'every gate reads placeholders')

    def test_editing_a_sample_clears_it(self):
        root, path = self.copy()
        first = next(p for p in site_state.readiness(root)['samples'] if p.startswith('sections.') and p.endswith('.intro'))
        key = first.split('.')[1]
        preset = json.loads(path.read_text())
        preset['sections'][key]['intro'] = 'Wording this business wrote itself, for its own customers.'
        path.write_text(json.dumps(preset))
        self.assertNotIn(first, site_state.readiness(root)['samples'])

    def test_form_labels_are_not_sample_copy(self):
        # A preset's "strings" are labels the factory wrote for that trade, not wording the business owes. Claims still read them.
        root, path = self.copy('construction')
        self.assertIn('strings', json.loads(path.read_text()))
        self.assertEqual([p for p in site_state.readiness(root)['samples'] if p.startswith('strings.')], [])
        self.assertTrue([p for p, _, _ in claims.rendered_strings(json.loads(path.read_text())) if p.startswith('strings.')])

    def test_the_factory_itself_has_no_samples(self):
        self.assertEqual(site_state.readiness(ROOT)['samples'], [])

    def test_owner_can_keep_neutral_wording_but_never_fictional_wording(self):
        root, path = self.copy()
        self.finish(root, path)
        preset = json.loads(path.read_text())
        preset['approved_claims'] = [f['text'] for f in claims.find(preset, root=root)]
        path.write_text(json.dumps(preset))
        fictional = [p for p, _, text in claims.rendered_strings(preset) if site_state.FICTIONAL.search(text)]
        self.assertTrue(fictional, 'the starter labels itself as an example')
        built = self.build(root)
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assertNotEqual(self.wf(root, 'approve', '--by', 'Owner').returncode, 0)
        refused = self.wf(root, 'approve', '--by', 'Owner', '--keep-sample-text')
        self.assertNotEqual(refused.returncode, 0, 'fictional wording is never kept')
        self.approve(root, path)
        self.assertEqual(site_state.readiness(root)['samples'], [])


class FinishedSiteTests(CopyCase):
    """What happens after approval. Every other test stops at a draft, so a public build could break unseen."""
    def setUp(self):
        super().setUp()
        self.root, path = self.copy()
        self.finish(self.root, path)
        self.approve(self.root, path)

    def test_an_approved_site_makes_a_public_build(self):
        intake = self.root / 'wrangler.toml'  # the form and its endpoint go on together, as in a real release
        intake.write_text(re.sub(r'(?m)^# (\[vars\]|ENQUIRY_ENABLED = "true")$', r'\1', intake.read_text()))
        built = self.build(self.root, '--base-url', 'https://ready.example/', HUGO_PARAMS_NOINDEX='false', HUGO_PARAMS_FORMENABLED='true')
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        hidden = {p.relative_to(self.root / 'public').as_posix() for p in (self.root / 'public').rglob('*.html')
                  if re.search(r'name="?robots"? content="?noindex', p.read_text())}
        self.assertEqual(hidden, {'404.html', 'contact/received/index.html'}, 'only the error page and the thank-you page stay out of search')

    def test_a_packaged_site_is_listed_until_its_form_code_is_current(self):
        # The owner edits a packaged site, so ./wf upgrade cannot reach it. The factory has to remember who has one.
        root, website = self.root, self.tmp / 'website'

        def listing():
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(package.main(['--list']), 0)
            return said.getvalue()

        with patch.object(package, 'REGISTER', self.tmp / 'packages.json'):
            self.assertIn('No packaged sites', listing())
            package.package(root, self.tmp / 'look', 'ready.example', draft=True)
            self.assertIn('No packaged sites', listing(), 'a draft is never handed over')
            package.package(root, website, 'ready.example')
            self.assertNotIn('noindex', (website / 'site/index.html').read_text(), 'the real thing may be found by search engines')
            for part in ('ready.example', 'Ready Co', str(website), 'current'):
                self.assertIn(part, listing())
            self.assertNotIn('OLDER', listing())
            # The factory's form code moves on: the client's copy is listed as older until the fix is put in that folder.
            (website / 'contact.js').write_text('// last month\n')
            self.assertIn('OLDER', listing())
            shutil.copy2(ROOT / 'functions/api/contact.js', website / 'contact.js')
            self.assertNotIn('OLDER', listing())
            # Without the folder, the list goes by what was handed over.
            shutil.rmtree(website)
            self.assertNotIn('OLDER', listing())
            with patch.object(package, 'digest', return_value='the code after a fix'):
                self.assertIn('OLDER', listing())
            # A damaged list is named, and stops the next package before its folder is written.
            (self.tmp / 'packages.json').write_text('{"ready.example": ')
            with self.assertRaisesRegex(ValueError, 'packages.json is damaged'):
                package.package(root, self.tmp / 'again', 'ready.example')
            self.assertFalse((self.tmp / 'again').exists())
            with contextlib.redirect_stderr(io.StringIO()) as said:
                self.assertEqual(package.main(['--list']), 1)
            self.assertIn('packages.json is damaged', said.getvalue())


class StageTests(CopyCase):
    def test_a_fictional_line_in_site_yaml_blocks_a_client_copy(self):
        # "Sample project. This client is fictional." used to pass a client's release gate.
        root, _ = self.copy()
        site = root / 'data/site.yaml'
        self.assertNotRegex(site.read_text(), r'(?m)^(work_notice|case_notice|plans):', 'unrendered sample lines stay behind')
        site.write_text(site.read_text() + 'case_notice: "Sample project. This client is fictional."\n')
        line = len(site.read_text().splitlines())
        self.assertIn(f'data/site.yaml:{line}', site_state.readiness(root)['placeholders'])
        # The factory's own site keeps the notice: its sample work really is fictional.
        self.assertFalse([p for p in site_state.readiness(ROOT)['placeholders'] if p.startswith('data/site.yaml')])

    def test_a_refused_release_and_a_broken_site_are_explained_with_codes(self):
        # A public build of a fresh copy is refused. Each reason carries its own code, not one guessed from the prose.
        root, path = self.copy()
        refused = self.build(root, '--json', HUGO_PARAMS_NOINDEX='false')
        self.assertNotEqual(refused.returncode, 0)
        codes = {e['code'] for e in json.loads(refused.stdout)['errors']}
        self.assertLessEqual({'RELEASE_REVIEW_STALE', 'RELEASE_PLACEHOLDER_TEXT', 'RELEASE_SAMPLE_TEXT'}, codes, codes)
        self.assertNotIn('ERROR', codes)
        self.assertNotIn('OUTPUT_REFERENCE_BROKEN', codes, 'a stale review is not a broken link')
        # Status exists to explain a broken site, so it names the problem instead of crashing on it.
        preset = json.loads(path.read_text())
        preset['sections'].pop(preset['pages']['home']['sections'][0]['content'])
        path.write_text(json.dumps(preset))
        status = self.wf(root, 'status')
        self.assertEqual(status.returncode, 1)
        self.assertIn('does not validate', status.stderr)
        self.assertNotIn('Traceback', status.stderr)
        self.assertTrue(json.loads(self.wf(root, 'status', '--json').stdout)['errors'][0]['code'].startswith(('CONTENT', 'PRESET')))
        # Broken JSON names its file.
        (root / 'data/tones.json').write_text('{"yellow": ')
        errors = factory.validate(root)
        self.assertIn('tones.json', errors[0])
        self.assertIn('not valid JSON', errors[0])

    def test_two_clients_on_one_preset_get_two_links(self):
        one, _ = self.copy(name='Oak Roofing', folder='one')
        two, _ = self.copy(name='Elm Roofing', folder='two')
        self.assertEqual((stage.label(one), stage.label(two)), ('oak-roofing', 'elm-roofing'))
        self.assertEqual(stage.label(ROOT), '258webco', 'the studio link does not move')



class StagingLinkTests(unittest.TestCase):
    """Run without a terminal, Wrangler replaces whatever is on an address, so stage.py has to refuse first."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='factory-links-')
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.one, self.two = self.tmp / 'one', self.tmp / 'two'
        self.one.mkdir()
        self.two.mkdir()
        self.enterContext(patch.object(stage, 'REGISTER', self.tmp / 'staging.json'))

    def dns(self, answer, resolver_works=True):
        """Stand in for DNS: a list of addresses, or the error a lookup of the link gives. The studio's own address answers."""
        def lookup(host, port):
            if isinstance(answer, Exception) and (host != stage.DOMAIN or not resolver_works):
                raise answer
            return answer if host != stage.DOMAIN else ['the studio site']
        return patch.object(stage.socket, 'getaddrinfo', side_effect=lookup)

    def test_a_link_belonging_to_another_folder_is_refused(self):
        with self.dns(stage.socket.gaierror(stage.socket.EAI_NONAME, 'unknown name')):
            stage.check_link('oak-roofing', self.one)
            stage.record_link('oak-roofing', self.one)
            stage.check_link('oak-roofing', self.one)
            with self.assertRaisesRegex(ValueError, 'already belongs to'):
                stage.check_link('oak-roofing', self.two, replace=True)

    def test_an_address_someone_else_uses_is_never_taken_over(self):
        with self.dns(['a real record']):
            with self.assertRaisesRegex(ValueError, 'already in use'):
                stage.check_link('shop', self.one)
            stage.check_link('shop', self.one, replace=True)  # the owner says it may go
            stage.record_link('shop', self.one)
            stage.check_link('shop', self.one)  # its own link, staged again after a change

    def test_a_deleted_copy_still_guards_its_live_link(self):
        stage.record_link('oak-roofing', self.tmp / 'deleted')
        with self.dns(['still live']), self.assertRaisesRegex(ValueError, 'already in use'):
            stage.check_link('oak-roofing', self.one)

    def test_no_answer_is_not_taken_as_free(self):
        with self.dns(stage.socket.gaierror(stage.socket.EAI_AGAIN, 'try again')), self.assertRaisesRegex(ValueError, 'Cannot tell'):
            stage.check_link('shop', self.one)

    def test_a_dead_resolver_is_not_taken_as_free(self):
        # A Mac with no DNS answers "unknown name" for every address, the studio's own included.
        unknown = stage.socket.gaierror(stage.socket.EAI_NONAME, 'nodename nor servname provided, or not known')
        with self.dns(unknown, resolver_works=False), self.assertRaisesRegex(ValueError, 'Cannot tell'):
            stage.check_link('shop', self.one)

    def test_a_damaged_list_is_named_not_guessed_at(self):
        stage.REGISTER.write_text('{"oak-roofing": ')
        with self.assertRaisesRegex(ValueError, 'staging.json is damaged'):
            stage.staged()
        with patch('builtins.print') as said:
            self.assertEqual(stage.main(['--list']), 1)
        self.assertIn('staging.json is damaged', str(said.call_args))

    def test_unstage_keeps_a_name_that_starts_with_stage(self):
        # "Stage Co" has the link stage-co and the Worker stage-stage-co. Dropping "stage-" would delete another client's site.
        (self.one / 'wrangler.toml').write_text('name = "Stage Co"\n')
        for target in ('stage-co', str(self.one)):
            stage.record_link('stage-co', self.one)
            stage.record_link('co', self.two)
            with patch.object(stage.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')) as ran, patch('builtins.print'):
                stage.unstage(target)
            self.assertEqual(ran.call_args.args[0][-4:], ['delete', '--name', 'stage-stage-co', '--force'], target)
            self.assertEqual(stage.staged(), {'co': str(self.two)}, target)

    def test_unstage_takes_the_name_of_the_worker_too(self):
        stage.record_link('oak-roofing', self.one)
        with patch.object(stage.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')) as ran, patch('builtins.print'):
            stage.unstage('stage-oak-roofing')
        self.assertEqual(ran.call_args.args[0][-2:], ['stage-oak-roofing', '--force'])
        self.assertEqual(stage.staged(), {})

    def test_unstage_does_not_report_success_for_a_link_that_never_was(self):
        answer = subprocess.CompletedProcess([], 1, '', 'This Worker does not exist on your account. [code: 10090]')
        with patch.object(stage.subprocess, 'run', return_value=answer), patch('builtins.print'):
            self.assertRaisesRegex(ValueError, 'No staging link named', stage.unstage, 'typo')

    def test_unstage_runs_where_wrangler_allows_it(self):
        # Wrangler looks for settings from its folder upwards, and refuses to delete a Worker inside a Pages project. The factory is one.
        fake = self.tmp / 'wrangler.py'
        fake.write_text('import pathlib, sys\nhere = pathlib.Path.cwd()\n'
                        'if any((folder / "wrangler.toml").is_file() for folder in (here, *here.parents)):\n'
                        '    raise SystemExit("a Workers-specific command in a Pages project")\n'
                        f'pathlib.Path({str(self.tmp / "asked")!r}).write_text(" ".join(sys.argv[1:]))\n')
        stage.record_link('oak-roofing', self.one)
        with patch.object(stage, 'WRANGLER', [sys.executable, str(fake)]), patch('builtins.print'), contextlib.chdir(ROOT):
            stage.unstage('oak-roofing')
        self.assertEqual((self.tmp / 'asked').read_text(), 'delete --name stage-oak-roofing --force')
        self.assertEqual(stage.staged(), {})

    def test_unstage_forgets_a_link_that_is_already_gone(self):
        # Removed in the Cloudflare dashboard: there is nothing left to delete, and the list must not keep it.
        for name, code, forgotten in (('gone', 10007, True), ('denied', 10000, False)):
            stage.record_link(name, self.one)
            answer = subprocess.CompletedProcess([], 1, '', f'A request to the Cloudflare API failed. [code: {code}]')
            with patch.object(stage.subprocess, 'run', return_value=answer), patch('builtins.print'):
                if forgotten:
                    stage.unstage(name)
                else:
                    self.assertRaisesRegex(ValueError, 'delete failed', stage.unstage, name)
            self.assertEqual(name not in stage.staged(), forgotten)


class PageTests(CopyCase):
    def add_page(self, path, linked):
        preset = json.loads(path.read_text())
        preset['pages']['locations'] = {**preset['pages']['about'], 'title': 'Locations', 'description': 'Where we work.'}
        if linked:
            first = preset['pages']['home']['sections'][0]['content']
            preset['sections'][first]['secondary'] = {'label': 'Locations', 'url': '/locations/'}
        path.write_text(json.dumps(preset))

    def test_a_page_added_to_the_preset_is_built(self):
        root, path = self.copy()
        self.add_page(path, linked=True)
        result = self.build(root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('<title>Locations', (root / 'public/locations/index.html').read_text())

    def test_a_page_nothing_links_to_is_an_error(self):
        root, path = self.copy()
        self.add_page(path, linked=False)
        self.assertIn('PAGE_UNREACHABLE', [e.code for e in factory.validate(root)])


class PrivacyTests(CopyCase):
    def test_every_form_preset_has_a_privacy_page_outside_the_menu(self):
        for preset in FORM_BUSINESSES:
            with self.subTest(preset):
                root, path = self.copy(preset, folder=preset)
                self.assertIn('privacy', json.loads(path.read_text())['pages'])
                self.assertNotIn('/privacy/', re.search(r'(?m)^navigation:.*$', (root / 'data/site.yaml').read_text()).group(0))

    def test_a_public_form_without_a_privacy_page_is_refused(self):
        root, path = self.copy()
        preset = json.loads(path.read_text())
        preset['pages'].pop('privacy', None)
        path.write_text(json.dumps(preset))
        result = self.build(root, HUGO_PARAMS_NOINDEX='false', HUGO_PARAMS_FORMENABLED='true')
        self.assertIn('privacy page', result.stderr)


class ClaimRuleTests(unittest.TestCase):
    def test_common_trade_claims_are_flagged(self):
        for text in ('The #1 roofer in town.', 'A 5-star rated crew.', '500 Happy Customers', 'Serving Rogers since 1998.',
                     'Bonded and ready.', 'Every roof has a 10-year warranty.', 'Established 1974.', '20+ Years of roofing.'):
            with self.subTest(text):
                data = {'pages': {'home': {'sections': [{'module': 'about', 'content': 'a'}]}}, 'sections': {'a': {'body': text}}}
                self.assertTrue(claims.find(data))

    def test_invented_everyday_claims_are_flagged(self):
        # In a probe, 18 of 19 claims an AI draft commonly invents passed the old rules.
        for text in ('Open 24/7.', 'Free estimates on every job.', 'Twenty years of experience.', 'Call (479) 555-0142.',
                     'Same-day service.', 'We reply within one business day.', 'Family owned.', 'Emergency call-outs.',
                     'No call-out fee.', 'Three generations of bakers.', 'Hundreds of happy customers.', 'Decades of experience.'):
            self.assertTrue(self.flagged(text), text)
        for text in ('Many websites are slow.', 'You can start the same day and edit pages yourself.',
                     'We bake bread and cakes for the neighborhood.', 'Tell us the date and what you have in mind.'):
            self.assertEqual(self.flagged(text), [], text)

    def test_a_number_the_brief_never_states_is_reported(self):
        preset = {'pages': {'home': {'title': 'Home', 'sections': [{'module': 'about', 'content': 'a'}]}},
                  'sections': {'a': {'intro': 'Cakes from $45, ordered 3 days ahead.', 'body': 'Call 479-555-0142. Open since 1998.'}}}
        brief = 'Cakes need 3 days notice. Phone (479) 555 0142.'
        self.assertEqual([number for _, number in claims.unsourced_numbers(preset, brief)], ['45', '1998'])

    def flagged(self, text, module='about', field='body'):
        content = {'items': [{'title': text[0], 'text': text[1]}]} if isinstance(text, tuple) else {field: text}
        return claims.find({'pages': {'home': {'sections': [{'module': module, 'content': 'a'}]}}, 'sections': {'a': content}})

    def test_a_no_before_a_comma_does_not_hide_a_claim(self):
        for text in ('No hidden fees, $99 a month.', 'No contracts, 100% satisfaction.', 'Never late, licensed and insured.'):
            self.assertTrue(self.flagged(text), text)
        for text in ('These are estimates, not a guarantee.', 'We do not guarantee results.', 'This is not a certified inspection.'):
            self.assertEqual(self.flagged(text), [], text)

    def test_counts_with_words_between_and_split_stats_are_flagged(self):
        for text in ('500 satisfied customers', 'Serving 300 local families', '50 percent off'):
            self.assertTrue(self.flagged(text), text)
        self.assertTrue(self.flagged(('Happy clients', '500+'), module='stats'))
        self.assertEqual(self.flagged(('Tracking and analytics scripts', '0'), module='stats'), [])

    def test_the_search_title_is_scanned(self):
        data = {'pages': {'home': {'seo_title': 'Best plumber in Rogers', 'sections': []}}, 'sections': {}}
        self.assertTrue(claims.find(data))

    def test_one_markdown_claim_is_approved_by_its_own_paragraph(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / 'content/about.md'  # a page whose own text is shown; a section's _index.md is not
            page.parent.mkdir()
            page.write_text('---\ntitle: About\n---\n\nA plain opening.\n\nTrusted by 200 clients.\n\nThe best crew.\n')
            data = {'pages': {'home': {'sections': []}}, 'sections': {}, 'approved_claims': ['Trusted by 200 clients.']}
            found = {f['match']: f['approved'] for f in claims.find(data, root=tmp)}
            self.assertEqual(found, {'200 clients': True, 'best': False})


class OperatorTests(CopyCase):
    def test_enter_through_facts_changes_nothing(self):
        root, path = self.copy()
        preset = json.loads(path.read_text())
        for section in preset['sections'].values():
            for item in section.get('items', []):
                if isinstance(item, dict) and item.get('title') == 'Email':
                    item['text'] = 'right@ready.test'
        path.write_text(json.dumps(preset))
        before = path.read_text(), (root / 'data/site.yaml').read_text()
        with patch('builtins.print'):
            wf.facts(root, ask=lambda _: '')
        self.assertEqual((path.read_text(), (root / 'data/site.yaml').read_text()), before)

    def test_approve_needs_a_current_build(self):
        root, _ = self.copy()
        with patch.object(site_state, 'readiness', return_value=dict(open_claims=[], placeholders=[], samples=[], fields={'a': 'b'})), \
                patch.object(wf, 'ROOT', root), patch('sys.stderr'):
            self.assertEqual(wf.main(['approve', '--by', 'Owner']), 1)
        self.assertFalse((root / 'data/content-review.json').exists())

    def test_one_added_site_line_does_not_unapprove_the_others(self):
        root, _ = self.copy()
        record = dict(version=1, reviewer='Owner', reviewed_at='2026-12-22', fields=site_state.readiness(root)['fields'])
        (root / 'data/content-review.json').write_text(json.dumps(record))
        site = root / 'data/site.yaml'
        site.write_text('short_name: "Ready"\n' + site.read_text())
        self.assertEqual(site_state.readiness(root)['changed_fields'], ['data/site.yaml'])

    def test_an_image_a_module_cannot_show_is_an_error(self):
        root, path = self.copy()
        preset = json.loads(path.read_text())
        section = next(s for page in preset['pages'].values() for s in page['sections'] if s['module'] == 'services')
        image = next(p for p in (root / 'assets/images').rglob('*') if p.suffix in ('.png', '.webp'))
        preset['sections'][section['content']]['items'][0]['image'] = image.relative_to(root / 'assets').as_posix()
        path.write_text(json.dumps(preset))
        self.assertIn('CONTENT_IMAGE_UNSUPPORTED', [e.code for e in factory.validate(root)])

    def test_open_on_a_busy_port_says_so(self):
        with socket.socket() as busy:
            busy.bind(('127.0.0.1', 0))
            busy.listen()
            result = self.build(ROOT, '--destination', str(self.tmp / 'out'), '--serve', '--port', str(busy.getsockname()[1]))
        self.assertNotIn('Traceback', result.stderr)
        self.assertIn('already in use', result.stderr)

    def test_finder_files_do_not_make_a_build_stale(self):
        root, _ = self.copy()
        before = site_state.source_inventory(root)
        (root / 'content/.DS_Store').write_text('x')
        self.assertEqual(site_state.source_inventory(root), before)

    def test_placeholder_links_and_emails_are_gaps(self):
        root, path = self.copy()
        preset = json.loads(path.read_text())
        hero = preset['pages']['home']['sections'][0]['content']
        preset['sections'][hero]['action'] = {'label': 'Email', 'url': 'mailto:hello@example.invalid'}
        path.write_text(json.dumps(preset))
        site = root / 'data/site.yaml'
        site.write_text(re.sub(r'(?m)^email:.*$', 'email: "To be confirmed"', site.read_text()))
        number = next(n for n, line in enumerate(site.read_text().splitlines(), 1) if line.startswith('email:'))
        gaps = site_state.readiness(root)['placeholders']
        self.assertIn(f'sections.{hero}.action.url', gaps)
        self.assertIn(f'data/site.yaml:{number}', gaps)

    def test_a_refused_backup_leaves_no_archive(self):
        root, _ = self.copy()
        (root / 'docs/link.md').symlink_to(root / 'README.md')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            wf.backup(root)
        self.assertEqual(list((root / 'reports').rglob('*.zip*')), [])

    def test_every_backup_can_be_restored(self):
        root, _ = self.copy()
        # The two registers live in an ignored folder, so a backup is the only other copy of who has which link and package.
        kept = ('CHANGELOG.md', 'docs/Notes 10:30.md', 'reports/staging.json', 'reports/packages.json')
        (root / 'reports').mkdir(exist_ok=True)
        for name in kept:
            (root / name).write_text('kept')
        restored = wf.restore(wf.backup(root), self.tmp / 'restored')
        self.assertEqual([(restored / name).read_text() for name in kept], ['kept'] * len(kept))

    def test_a_backup_never_holds_visitors_messages(self):
        root, _ = self.copy()
        for name in ('enquiries-to-read.md', 'enquiries.csv', 'CLIENT-NOTES.md'):
            (root / name).write_text('kept out or in')
        with zipfile.ZipFile(wf.backup(root)) as archive:
            names = archive.namelist()
        self.assertIn('CLIENT-NOTES.md', names)
        self.assertEqual([name for name in names if Path(name).name.startswith('enquiries') and Path(name).suffix != '.py'], [])

    def test_status_reads_like_a_sentence(self):
        text = wf.summary(dict(project='P', build_current=True, build_problems=[], placeholders=[], samples=[], owner_review='current',
                               changed_fields=[], next_action='go',
                               open_claims=[dict(code='X', path='sections.a', match='$5', text='$5', reason='a price', approved=False)]))
        self.assertIn('sections.a: a price', text)
        self.assertNotIn('{', text)

    def test_a_broken_plan_file_is_a_plain_error(self):
        plan = self.tmp / 'plan.json'
        plan.write_text('{"version": 1, "projects": [')
        for command in (['from_plan.py', str(plan)], ['factory_run.py', '--plan', str(plan), str(self.tmp / 'site')]):
            result = subprocess.run([sys.executable, str(ROOT / 'scripts' / command[0]), *command[1:]], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('Traceback', result.stderr, command[0])

    def test_one_broken_site_does_not_stop_the_care_report(self):
        import http.client
        import care
        with patch.object(care.smoke, 'fetch', side_effect=http.client.IncompleteRead(b'')):
            text, failed = care.report(['https://one.example', 'https://two.example'])
        self.assertTrue(failed)
        self.assertIn('https://two.example', text)

    def test_upgrade_never_sends_the_staging_script(self):
        self.assertFalse(upgrade.owned('scripts/stage.py', upgrade.factory_only()))

    def test_verify_uses_the_project_venv(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '.venv/bin').mkdir(parents=True)
            self.assertEqual(verify.environment(Path(tmp))['PATH'].split(os.pathsep)[0], str(Path(tmp) / '.venv/bin'))
            self.assertEqual(verify.environment(Path(tmp) / 'none')['PATH'], os.environ['PATH'])


class MenuTests(CopyCase):
    def menu(self, root, *links):
        """Build with these extra menu links; return the build result and the header menu's HTML."""
        site = root / 'data/site.yaml'
        text = site.read_text()
        block = factory.site_block(text, 'navigation').group(0)
        entries = json.loads(block.split(':', 1)[1]) + [dict(label=label, url=url) for label, url in links]
        site.write_text(factory.replace_block(text, 'navigation', entries))
        result = self.build(root)
        page = (root / 'public/index.html').read_text() if result.returncode == 0 else ''
        return result, page.split('header__nav', 1)[-1].split('</nav>', 1)[0]

    def test_a_one_page_site_gets_a_menu_of_its_own_sections(self):
        root, _ = self.copy('creator-audio')
        result, menu = self.menu(root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(menu, r'<a href="?/#collection"?>Episodes</a>')
        self.assertEqual(menu.count('aria-current'), 1, 'a section of this page is not the current page')

    def test_a_menu_link_may_lead_outside_or_to_a_section(self):
        root, _ = self.copy('creator-audio')
        result, menu = self.menu(root, ('Shop', 'https://shop.example/store'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(menu, r'<a href="?https://shop\.example/store"?>Shop</a>')

    def test_a_menu_link_to_a_page_left_out_leaves_the_menu_and_is_named_before_launch(self):
        root, _ = self.copy('creator-audio')
        result, menu = self.menu(root, ('Lost', '/no-such-page/'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('Lost', menu)
        self.assertIn('never see them: /no-such-page/\n', wf.launch_check(root, site_state.readiness(root))[0])

    def test_a_bad_menu_address_is_named_before_hugo_runs(self):
        # ./wf status and the agents' validate tool run this check. Without it they called the site valid and the build then stopped.
        root, _ = self.copy('creator-audio')
        site = root / 'data/site.yaml'
        text = site.read_text()

        def codes(*urls):
            site.write_text(factory.replace_block(text, 'navigation', [dict(label='Lost', url=url) for url in urls]))
            return [getattr(error, 'code', None) for error in factory.validate(root)]
        self.assertEqual(codes('/', '/#collection', '/about/#team', 'https://shop.example/store'), [])
        for url in ('http://shop.example/', '//shop.example/', 'https://', '/\\shop.example/', 'javascript:alert(1)', 'shop'):
            self.assertEqual(codes(url), ['SITE_MENU_LINK_INVALID'], url)
        self.assertEqual([getattr(error, 'code', None) for error in factory.validate(ROOT)], [], 'the block form in the master is read too')

    def test_a_broken_menu_link_stops_the_build(self):
        for n, url in enumerate(('/#no-such-section', 'http://shop.example/', '//shop.example/', 'https://', '/\\shop.example/')):
            with self.subTest(url):
                root, _ = self.copy('creator-audio', folder=f'copy-{n}')
                result, _ = self.menu(root, ('Lost', url))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(url, result.stdout + result.stderr)


class BrandingTests(CopyCase):
    """A client site carries the client's mark, never the factory's."""

    def head_and_mark(self, root):
        result = self.build(root)
        self.assertEqual(result.returncode, 0, result.stderr)
        page = (root / 'public/index.html').read_text()
        return page.split('</head>', 1)[0], page.split('class="brand"' if 'class="brand"' in page else 'class=brand', 1)[1].split('</a>', 1)[0]

    def test_a_copy_without_a_logo_shows_its_name_and_its_own_letter(self):
        root, _ = self.copy(name='Élan Bakery')
        self.assertFalse(list((root / 'static').glob('*icon*')), 'the 258 Web Co. icons stay behind')
        head, mark = self.head_and_mark(root)
        self.assertNotIn('<svg', mark)
        self.assertIn('Élan Bakery', mark)
        self.assertNotIn('apple-touch-icon', head)
        self.assertRegex(head, r'rel="?icon"? href="?/icon\.svg')
        icon = (root / 'public/icon.svg').read_text()
        self.assertIn('>É<', icon)
        accent = re.search(r'"accent": "(#\w+)"|accent: "(#\w+)"', (root / 'data/site.yaml').read_text())
        self.assertIn(accent.group(1) or accent.group(2), icon, 'the icon wears the site accent')

    def test_every_class_the_brand_layer_styles_still_exists(self):
        """assets/scss/brands/ restyles the shared templates by class name, so a rename there would
        quietly undress the 258 Web Co. site. Each name must still be written in a class attribute of a
        template or script: "footer" in `partial "footer.html"` or "button" in `type="button"` does not count."""
        def without_comments(text):
            return re.sub(r'\{\{/\*.*?\*/\}\}|/\*.*?\*/|(?m:^\s*//[^\n]*$)', '', text, flags=re.S)
        def classes(markup):
            # A template action inside the attribute has quotes of its own: class="fm-faq{{ if eq $v "columns" }} fm-faq-columns{{ end }}"
            plain = re.sub(r'\{\{.*?\}\}', lambda action: action.group(0).replace('"', ' '), markup, flags=re.S)
            values = re.findall(r'class=(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))', plain)
            return set(re.findall(r'[A-Za-z][\w-]*', ' '.join(''.join(value) + ' ' for value in values)))
        self.assertEqual(classes('{{ partial "footer.html" . }}<button type="button" class=brand>{{ site.header }}'), {'brand'})
        self.assertIn('fm-faq-columns', classes('<div class="fm-faq{{ if eq $v "columns" }} fm-faq-columns{{ end }}">'))
        written = classes('\n'.join(without_comments(path.read_text()) for folder in ('layouts', 'assets/js')
                                    for path in (ROOT / folder).rglob('*') if path.suffix in ('.html', '.js')))
        registry = json.loads((ROOT / 'data/modules.json').read_text())
        built = {f'fm--{name}' for key, module in registry.items() for name in (key, *module['variants'])}  # module.html joins these
        for sheet in (ROOT / 'assets/scss/brands').glob('*.scss'):
            heads = re.findall(r'([^{};]+)\{', re.sub(r'#\{[^}]*\}', '', without_comments(sheet.read_text())))
            used = {name for head in heads if not head.strip().startswith('@') for name in re.findall(r'\.([A-Za-z][\w-]*)', head)}
            self.assertGreater(len(used), 40, 'the scan still reads the selectors')
            gone = sorted(used - built - written)
            self.assertEqual(gone, [], f'{sheet.name} styles classes no template prints')

    def test_a_logo_file_is_used_for_the_header_and_the_tab(self):
        root, _ = self.copy()
        (root / 'assets/images').mkdir(parents=True, exist_ok=True)
        (root / 'assets/images/logo.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><path d="M0 0h10v10z"/></svg>')
        site = root / 'data/site.yaml'
        text = site.read_text()
        site.write_text(text + 'logo: "images/logo.svg"\n')
        head, mark = self.head_and_mark(root)
        self.assertRegex(mark, r'class="?brand__logo')
        self.assertIn('Ready Co', mark, 'the name stays, so the link has words')
        self.assertRegex(head, r'rel="?icon"? href="?/images/logo')
        self.assertIn('assets/images/logo.svg', site_state.readiness(root)['fields'], 'a new logo needs a fresh review')
        for bad in ('images/missing.svg', 'https://cdn.example/logo.svg', '../logo.svg', 'images/../../secret.svg'):
            with self.subTest(bad):
                site.write_text(text + f'logo: "{bad}"\n')
                self.assertIn('SITE_LOGO_INVALID', [getattr(e, 'code', None) for e in factory.validate(root)])


class SearchDataTests(CopyCase):
    def nodes(self, root, page):
        text = (root / 'public' / page).read_text()
        found = [json.loads(raw) for raw in re.findall(r'<script type="?application/ld\+json"?>(.*?)</script>', text)]
        return {node['@type']: node for node in found}, text.split('<body', 1)[1]

    def test_search_data_comes_from_the_sections_on_the_page(self):
        root, path = self.copy('restaurant')
        self.assertEqual(self.build(root).returncode, 0)
        preset = json.loads(path.read_text())
        seen = set()
        for key, page in preset['pages'].items():
            nodes, body = self.nodes(root, 'index.html' if key == 'home' else f'{key}/index.html')
            kinds = {s['module'] for s in page['sections']}
            for module, kind in (('faq', 'FAQPage'), ('services', 'ItemList'), ('menu', 'Menu')):
                self.assertEqual(kind in nodes, module in kinds, f'{key}: {kind}')
                seen |= {kind} & set(nodes)
            self.assertEqual('BreadcrumbList' in nodes, key != 'home')
            if key != 'home':
                self.assertEqual(nodes['BreadcrumbList']['itemListElement'][-1]['name'], page['title'])
            for dish in nodes.get('Menu', {}).get('hasMenuItem', []):
                self.assertIn(dish['name'].replace('&', '&amp;'), body, 'only what the page shows')
        self.assertIn('Menu', seen)


class WordingTests(CopyCase):
    def test_a_preset_can_reword_what_the_templates_print(self):
        root, path = self.copy('agency')
        preset = json.loads(path.read_text())
        self.assertTrue(any(s['module'] == 'comparison' and s['variant'] == 'table' for p in preset['pages'].values() for s in p['sections']))
        self.assertEqual(self.build(root).returncode, 0)
        pages = ''.join(p.read_text() for p in (root / 'public').rglob('*.html'))
        self.assertIn('Options compared', pages)
        self.assertNotIn('Illustrative engagement options', pages)
        preset['strings'] = {'comparison_caption': 'How the two routes differ'}
        path.write_text(json.dumps(preset))
        self.assertEqual(self.build(root).returncode, 0)
        pages = ''.join(p.read_text() for p in (root / 'public').rglob('*.html'))
        self.assertIn('How the two routes differ', pages)
        self.assertNotIn('Options compared', pages)
        self.assertIn('strings.comparison_caption', site_state.readiness(root)['fields'], 'new wording needs a fresh review')

    def test_link_wording_must_keep_the_item_name(self):
        for wording, fine in (('See %s', True), ('Read more', False), ('%s: %s', False), ('100% of %s', False)):
            with self.subTest(wording):
                preset = json.loads((ROOT / 'data/presets/agency.json').read_text())
                preset['strings'] = {'explore_item': wording}
                errors = [e for e in factory.validate(ROOT, extra_presets={'probe': preset}) if e.startswith('probe')]
                self.assertEqual(not errors, fine, errors)


class LocalBusinessTests(CopyCase):
    def test_confirmed_phone_hours_and_place_reach_visitors_and_search(self):
        root, _ = self.copy('restaurant')
        wf.write_facts(root, {'phone': '(479) 555-0142', 'hours': 'Tue to Sat, 5 to 10 pm', 'location': 'Rogers, AR'})
        result = self.build(root)
        self.assertEqual(result.returncode, 0, result.stderr)
        for page in ('index.html', 'contact/index.html'):
            footer = (root / 'public' / page).read_text().split('<footer', 1)[1]
            for shown in ('tel:4795550142', '(479) 555-0142', 'Tue to Sat, 5 to 10 pm', 'Rogers, AR'):
                self.assertIn(shown, footer, page)
        data = json.loads(re.search(r'ld\+json"?>(.*?)</script>', (root / 'public/index.html').read_text()).group(1))
        self.assertEqual((data['@type'], data['telephone']), ('Restaurant', '(479) 555-0142'))

    def test_unconfirmed_details_never_reach_the_footer(self):
        root, _ = self.copy('restaurant')
        self.assertEqual(self.build(root).returncode, 0)
        footer = (root / 'public/index.html').read_text().split('<footer', 1)[1]
        self.assertNotIn('to be confirmed', footer.lower())
        self.assertNotIn('tel:', footer)

    def test_a_bad_phone_number_changes_nothing(self):
        root, _ = self.copy()
        before = (root / 'data/site.yaml').read_text()
        with self.assertRaisesRegex(ValueError, 'phone'):
            wf.write_facts(root, {'phone': 'call us'})
        self.assertEqual((root / 'data/site.yaml').read_text(), before)

    def contact_items(self, path, *items):
        """Make these the contact section's items, each a (title, text) or (title, text, url)."""
        preset = json.loads(path.read_text())
        key = next(s['content'] for page in preset['pages'].values() for s in page['sections'] if s['module'] == 'contact')
        preset['sections'][key]['items'] = [dict(zip(('title', 'text', 'url'), item)) for item in items]
        path.write_text(json.dumps(preset))
        return key

    def test_the_contact_page_cannot_contradict_the_site_details(self):
        root, path = self.copy()
        wf.write_facts(root, {'email': 'owner@ready.test', 'phone': '+1 (479) 555-0142'})
        for item, agrees in [
            (('Email', 'Owner@Ready.test'), True), (('Email', 'owner@ready.test or bookings@ready.test.'), True),
            (('Email', 'To be confirmed'), True), (('Sales email', 'sales@ready.test'), True),
            (('Phone', '479-555-0142'), True), (('Phone', '479 555 0142 9-5 weekdays'), True),
            (('Phone', 'Ask at the desk, 09:00-17:00'), True), (('Phone', '479.555.0142', 'tel:+14795550142'), True),
            (('Phone', 'Lines open 8.00-17.00'), True), (('Phone', '479.555.0142, 8.00-17.00'), True),
            (('Email', 'old@ready.test'), False), (('Phone', '(479) 555-9999'), False),
            (('E-mail', 'old@ready.test'), False), (('Phone number', '(479) 555-9999, 8.00-17.00'), False),
            (('Email', 'owner@ready.test', 'mailto:old@ready.test'), False), (('Telephone', '479-555-0142', 'tel:4795559999'), False),
        ]:
            with self.subTest(item):
                self.contact_items(path, item)
                codes = [getattr(e, 'code', None) for e in factory.validate(root)]
                self.assertEqual(codes, [] if agrees else ['FACTS_DISAGREE'])

    def test_an_extension_in_the_site_details_is_not_a_disagreement(self):
        root, path = self.copy()
        site = root / 'data/site.yaml'
        site.write_text(re.sub(r'(?m)^phone:.*$', 'phone: "479-555-0142 ext. 12"', site.read_text()))
        self.contact_items(path, ('Phone', '(479) 555-0142'))
        self.assertEqual(factory.validate(root), [])
        self.contact_items(path, ('Phone', '(479) 555-9999'))
        self.assertEqual([getattr(e, 'code', None) for e in factory.validate(root)], ['FACTS_DISAGREE'])

    def test_a_new_fact_replaces_the_old_link_too(self):
        root, path = self.copy()
        key = self.contact_items(path, ('Email', 'old@ready.test', 'mailto:old@ready.test'),
                                 ('Phone', '479-555-9999', 'tel:4795559999'), ('Office hours', 'Sample hours'))
        self.assertFalse(wf.write_facts(root, {'email': 'new@ready.test', 'phone': '(479) 555-0142', 'hours': 'Mon to Fri, 8 to 5'}))
        self.assertEqual(json.loads(path.read_text())['sections'][key]['items'], [
            {'title': 'Email', 'text': 'new@ready.test', 'url': 'mailto:new@ready.test'},
            {'title': 'Phone', 'text': '(479) 555-0142', 'url': 'tel:4795550142'},
            {'title': 'Office hours', 'text': 'Mon to Fri, 8 to 5'}])
        self.assertFalse(wf.write_facts(root, {'phone': ''}))
        self.assertEqual(json.loads(path.read_text())['sections'][key]['items'][1], {'title': 'Phone', 'text': 'To be confirmed'})

    def test_forms_for_patients_and_diners_do_not_ask_for_a_budget(self):
        for preset in ('clinic', 'restaurant', 'nonprofit'):
            with self.subTest(preset):
                root, _ = self.copy(preset, folder=preset)
                self.assertEqual(self.build(root).returncode, 0)
                page = (root / 'public/contact/index.html').read_text()
                self.assertNotIn('name=budget', page)
                self.assertNotIn('Tell us about your project', page)

    def test_trade_starters_do_not_answer_questions_about_websites(self):
        for preset in ('contractor', 'consultant', 'local-service'):
            text = json.dumps(json.loads((ROOT / f'data/presets/{preset}.json').read_text())['sections']['faq'])
            self.assertNotRegex(text, 'the pages you need|modular structure|reorder sections', preset)

    def test_a_map_link_in_visit_details_is_shown(self):
        root, path = self.copy('clinic')
        preset = json.loads(path.read_text())
        key = next(s['content'] for page in preset['pages'].values() for s in page['sections'] if s['module'] == 'visit')
        for page in preset['pages'].values():
            for section in page['sections']:
                if section['module'] == 'visit':
                    section['variant'] = 'details'
        preset['sections'][key]['items'][0].update(url='https://maps.example.com/clinic', link_label='Get directions')
        path.write_text(json.dumps(preset))
        self.assertEqual(self.build(root).returncode, 0)
        self.assertIn('Get directions', (root / 'public/contact/index.html').read_text())

    def test_brief_without_an_inbox_offers_no_email_button(self):
        root, _ = self.copy('construction')
        self.assertEqual(self.build(root).returncode, 0)
        self.assertNotIn('data-brief-email', (root / 'public/estimate/index.html').read_text())
        wf.write_facts(root, {'email': 'owner@ready.test'})
        self.assertEqual(self.build(root).returncode, 0)
        self.assertIn('data-brief-email', (root / 'public/estimate/index.html').read_text())

    def test_creator_site_has_no_empty_pieces(self):
        for preset in ('creator-audio', 'creator-portfolio', 'creator-writer'):
            with self.subTest(preset):
                root, _ = self.copy(preset, folder=preset)
                self.assertEqual(self.build(root).returncode, 0)
                page = (root / 'public/index.html').read_text()
                self.assertNotRegex(page, r'<aside><span[^>]*>↗</span><p></p>|<p class="?eyebrow"?>(?:<span[^>]*></span>)?\s*</p>')
                self.assertNotIn('Contact: \n', (root / 'public/llms.txt').read_text())
                self.assertNotIn('Let’s talk', page.split('<footer', 1)[1])

    def test_cleared_optional_fields_still_compile(self):
        import from_plan
        registry = json.loads((ROOT / 'data/modules.json').read_text())
        cleared = {'title': 'One', 'text': 'Text', 'badge': '', 'value': '', 'phase': '', 'bullets': ['']}
        section = dict(kind='services', title='Services', body='', cta='', target='', content={
            'title': 'Services', 'label': '', 'notice': '', 'items': [cleared], 'action': {'label': '', 'url': ''}})
        plan = dict(name='Plan', pages=[dict(name='Home', sections=[
            dict(kind='hero', title='Hi', body='There', cta='Go', target='/contact/'), section])])
        _, preset = from_plan.convert_plan_to_preset(plan, registry)
        self.assertFalse([s for s in preset['sections'].values() if s.get('action') == {'label': '', 'url': ''}])


class HandoverTests(CopyCase):
    def test_no_real_client_is_named_in_a_starter(self):
        for file in [*(ROOT / 'data/presets').glob('*.json'), *(ROOT / 'content').rglob('*.md')]:
            self.assertNotIn('Jones Construction', file.read_text(), file.name)

    def test_client_deploy_guide_reaches_a_checked_live_site(self):
        root, _ = self.copy()
        guide = (root / 'docs/cloudflare-setup.md').read_text()
        for needed in ('HUGO_PARAMS_NOINDEX=false', '--base-url', 'Custom domains', 'CF_EMAIL_TOKEN', 'smoke.py', './wf approve'):
            self.assertIn(needed, guide)
        self.assertNotIn('set that variable on the Pages', guide)

    def test_ejected_copy_carries_real_evidence(self):
        root, _ = self.copy()
        self.assertEqual(self.build(root).returncode, 0)
        result = subprocess.run([sys.executable, str(root / 'scripts/eject.py'), str(self.tmp / 'out'), '--draft'],
                                env=build.environment(), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.tmp / 'out/docs/acceptance.md').exists(), 'the "not yet verified" stub is not evidence')
        self.assertIn('Automated checks', (self.tmp / 'out/docs/handover.md').read_text())
        self.assertFalse((self.tmp / 'out/data/sample-copy.json').exists())


if __name__ == '__main__':
    unittest.main()
