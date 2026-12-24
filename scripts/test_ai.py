#!/usr/bin/env python3
"""AI drafting and the one-command run, against a local stand-in for the Messages API.

No network and no API key: ANTHROPIC_BASE_URL points the real Anthropic SDK at a tiny
local server that records each request and answers with a recorded draft.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import draft_plan  # noqa: E402
import factory_run  # noqa: E402

RECORDED = (ROOT / 'evals/recorded/bakery.json').read_text()

class FakeAPI(BaseHTTPRequestHandler):
    requests, reply = [], {}
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['content-length'])))
        FakeAPI.requests.append(dict(path=self.path, headers=dict(self.headers), body=body))
        # A list answers one request each, in order, so a test can script a refused draft and its repair.
        reply = FakeAPI.reply.pop(0) if isinstance(FakeAPI.reply, list) else FakeAPI.reply
        payload = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header('content-type', 'application/json')
        self.send_header('content-length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def log_message(self, *args):
        pass

def message(text, stop='end_turn'):
    return {'id': 'msg_test', 'type': 'message', 'role': 'assistant', 'model': draft_plan.MODEL,
            'content': [{'type': 'text', 'text': text}] if text else [], 'stop_reason': stop,
            'stop_sequence': None, 'usage': {'input_tokens': 10, 'output_tokens': 10}}

class AITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.drafts_tmp = tempfile.TemporaryDirectory(prefix='test-ai-drafts-')
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), FakeAPI)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.env = {'ANTHROPIC_BASE_URL': f'http://127.0.0.1:{cls.server.server_address[1]}', 'ANTHROPIC_API_KEY': 'test-key',
                   'WF_DRAFTS_DIR': cls.drafts_tmp.name}
        cls.saved = {k: os.environ.get(k) for k in cls.env}
        os.environ.update(cls.env)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.drafts_tmp.cleanup()
        for key, value in cls.saved.items():
            os.environ.pop(key, None) if value is None else os.environ.__setitem__(key, value)

    def setUp(self):
        FakeAPI.requests.clear()
        FakeAPI.reply = message(RECORDED)

    def test_usage_reports_tokens_and_the_model_that_answered(self):
        usage = {}
        draft_plan.draft('A bakery brief.', usage=usage)
        self.assertEqual((usage['input_tokens'], usage['output_tokens'], usage['cache_read_tokens']), (10, 10, 0))
        self.assertEqual(usage['served_by'], usage['requested'])
        FakeAPI.reply = dict(message(RECORDED), model='claude-opus-4-8')
        draft_plan.draft('A bakery brief.', usage=usage)
        self.assertEqual((usage['requested'], usage['served_by']), (draft_plan.MODEL, 'claude-opus-4-8'),
                         'a fallback must be visible, not silent')

    def test_request_uses_structured_output_and_fallbacks(self):
        result = draft_plan.draft('A bakery brief.', source='bakery.md')
        sent = FakeAPI.requests[0]
        body = sent['body']
        self.assertEqual(body['model'], 'claude-opus-5-5')
        self.assertEqual(body['fallbacks'], 'default')
        self.assertIn('server-side-fallback-2026-07-01', sent['headers'].get('anthropic-beta', ''))
        self.assertEqual(body['output_config']['format']['type'], 'json_schema')
        self.assertEqual(body['thinking'], {'type': 'adaptive'})
        self.assertIn('To be confirmed', body['system'])
        project = result['projects'][0]
        self.assertEqual(project['name'], 'Rise & Crumb Bakery')
        self.assertEqual([p['name'] for p in project['pages']], ['Home', 'Cakes', 'Contact'])
        self.assertEqual(project['pages'][0]['sections'][0]['kind'], 'Introduction', 'planner labels, not module keys')
        self.assertTrue(all(s['state'] == 'draft' for p in project['pages'] for s in p['sections']))

    def test_a_draft_keeps_intro_items_and_search_text_apart(self):
        project = draft_plan.draft('A bakery brief.')['projects'][0]
        contact = project['pages'][2]
        find_us = contact['sections'][1]
        self.assertEqual(find_us['contentVersion'], 1, "the planner's own structured form, so each item is editable")
        self.assertEqual([i['title'] for i in find_us['content']['items']], ['Opening hours', 'Address'])
        self.assertNotIn('Opening hours', find_us['content']['intro'], 'the items are not repeated as the intro')
        self.assertNotEqual(contact['description'], contact['purpose'], 'the planning note is not the search text')
        import from_plan
        _, preset = from_plan.convert_plan_to_preset({'version': 1, 'projects': [project]}, json.loads((ROOT / 'data/modules.json').read_text()))
        self.assertEqual(preset['pages']['contact']['description'], contact['description'])
        self.assertEqual(list(preset['pages']), ['home', 'cakes', 'contact'], 'a second compile changes nothing')

    def test_a_number_the_brief_never_gave_is_named_for_the_reviewer(self):
        invented = json.loads(RECORDED)
        invented['pages'][0]['sections'][0]['intro'] += ' Baking since 1987.'
        FakeAPI.reply = message(json.dumps(invented))
        notes = draft_plan.draft('Cakes must be ordered at least 3 days ahead.')['projects'][0]['notes']
        self.assertIn('1987', notes)
        self.assertNotIn('3 (', notes, 'a number the brief states is not reported')

    def test_a_refused_draft_gets_exactly_one_repair_call(self):
        crowded = json.loads(RECORDED)
        services = crowded['pages'][0]['sections'][1]
        services['items'] = [dict(services['items'][0], title=f'Loaf {n}') for n in range(9)]
        FakeAPI.reply = [message(json.dumps(crowded)), message(RECORDED)]
        usage = {}
        project = draft_plan.draft('A bakery brief.', usage=usage)['projects'][0]
        self.assertEqual(len(FakeAPI.requests), 2)
        asked = FakeAPI.requests[1]['body']['messages'][0]['content']
        self.assertIn('9 items, but a section holds 8 at most', asked, 'the model is told exactly what was refused')
        self.assertIn('Loaf 8', asked, 'and shown the plan it has to correct')
        self.assertIn('8 at most', FakeAPI.requests[0]['body']['system'], 'the limit is in the first prompt too')
        self.assertEqual((usage['input_tokens'], usage['repaired']), (20, True), 'both paid calls are counted')
        self.assertEqual(len(project['pages'][0]['sections'][1]['content']['items']), 3)
        FakeAPI.requests.clear()
        FakeAPI.reply = [message(json.dumps(crowded)), message(json.dumps(crowded)), message(RECORDED)]
        with self.assertRaisesRegex(SystemExit, 'could not be built either'):
            draft_plan.draft('A bakery brief.')
        self.assertEqual(len(FakeAPI.requests), 2, 'never a third paid call')

    def test_refusal_and_truncation_fail_plainly(self):
        FakeAPI.reply = message('', stop='refusal')
        with self.assertRaisesRegex(SystemExit, 'declined'):
            draft_plan.draft('brief')
        FakeAPI.reply = message('{"name": "cut', stop='max_tokens')
        with self.assertRaisesRegex(SystemExit, 'cut off'):
            draft_plan.draft('brief')

    def test_off_schema_answer_is_rejected(self):
        FakeAPI.reply = message(json.dumps({'name': 'X'}))
        with self.assertRaisesRegex(SystemExit, 'plan format'):
            draft_plan.draft('brief')

    def test_brief_to_checked_client_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            brief = Path(tmp) / 'bakery.md'
            brief.write_text((ROOT / 'evals/briefs/bakery.md').read_text())
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/factory_run.py'), str(brief), str(Path(tmp) / 'site')],
                                    capture_output=True, text=True, env={**os.environ, **self.env})
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            dest = Path(tmp) / 'site'
            self.assertEqual(json.loads((dest / 'data/factory.json').read_text())['preset'], 'rise-crumb-bakery')
            self.assertEqual([p.name for p in (dest / 'data/presets').iterdir()], ['rise-crumb-bakery.json'])
            home = (dest / 'public/index.html').read_text()
            self.assertIn('Rise & Crumb Bakery', home)
            self.assertIn('href=/cakes/>', home, 'every page is in the menu')
            self.assertIn('noindex', home)
            self.assertTrue((dest / 'public/cakes/index.html').is_file())
            reviewed = (dest / 'docs/plan-review.md').read_text()
            self.assertIn('opening hours', reviewed)
            self.assertNotIn('consultant', (dest / 'data/factory.json').read_text())
            self.assertFalse((ROOT / 'data/presets/rise-crumb-bakery.json').exists(), 'the master must not change')

class FailedRunTest(unittest.TestCase):
    def test_failed_copy_is_removed_so_it_can_be_retried(self):
        plan = json.loads(RECORDED)
        original = factory_run.new_site.apply_preset
        def broken(*args, **kwargs):
            raise ValueError('disk trouble')
        factory_run.new_site.apply_preset = broken
        try:
            with tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / 'site'
                with self.assertRaisesRegex(ValueError, 'disk trouble'):
                    factory_run.run(plan, dest)
                self.assertFalse(dest.exists(), 'a half-made copy must not block a retry')
        finally:
            factory_run.new_site.apply_preset = original

if __name__ == '__main__':
    unittest.main()
