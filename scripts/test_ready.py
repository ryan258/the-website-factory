#!/usr/bin/env python3
"""'Ready' means ready: the 2026-12-21 review's Phase 1 gaps. Local copies only; nothing is published."""
import itertools
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build  # noqa: E402
import claims  # noqa: E402
import factory  # noqa: E402
import new_site  # noqa: E402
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
        count = itertools.count()
        def rewrite(value):
            if isinstance(value, dict):
                return {k: rewrite(v) for k, v in value.items()}
            if isinstance(value, list):
                return [rewrite(v) for v in value]
            return f'Real wording {next(count)}' if isinstance(value, str) and site_state.FICTIONAL.search(value) else value
        preset['sections'], preset['pages'] = rewrite(preset['sections']), rewrite(preset['pages'])
        path.write_text(json.dumps(preset))
        built = self.build(root)
        self.assertEqual(built.returncode, 0, built.stderr)
        kept = self.wf(root, 'approve', '--by', 'Owner', '--keep-sample-text')
        self.assertEqual(kept.returncode, 0, kept.stderr)
        self.assertEqual(site_state.readiness(root)['samples'], [])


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

    def test_a_link_belonging_to_another_folder_is_refused(self):
        one, _ = self.copy(name='Oak Roofing', folder='one')
        two, _ = self.copy(name='Oak Roofing', folder='two')
        register = self.tmp / 'staging.json'
        stage.claim_link('oak-roofing', one, register)
        stage.claim_link('oak-roofing', one, register)
        with self.assertRaisesRegex(ValueError, 'already'):
            stage.claim_link('oak-roofing', two, register)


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
        (root / 'docs/Notes 10:30.md').write_text('kept')
        restored = wf.restore(wf.backup(root), self.tmp / 'restored')
        self.assertEqual((restored / 'docs/Notes 10:30.md').read_text(), 'kept')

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

    def test_a_cleared_action_still_compiles(self):
        import from_plan
        registry = json.loads((ROOT / 'data/modules.json').read_text())
        section = dict(kind='services', title='Services', body='', cta='', target='', content={
            'title': 'Services', 'items': [{'title': 'One', 'text': 'Text'}], 'action': {'label': '', 'url': ''}})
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
