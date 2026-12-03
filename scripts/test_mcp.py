#!/usr/bin/env python3
"""The MCP server speaks JSON-RPC over stdio and its tools answer correctly."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import draft_plan  # noqa: E402

class Session:
    def __init__(self):
        self.process = subprocess.Popen([sys.executable, str(ROOT / 'scripts/mcp_server.py')], cwd=ROOT,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.next_id = 0

    def send(self, method, params=None, notify=False):
        message = {'jsonrpc': '2.0', 'method': method, 'params': params or {}}
        if not notify:
            self.next_id += 1
            message['id'] = self.next_id
        self.process.stdin.write(json.dumps(message) + '\n')
        self.process.stdin.flush()
        return None if notify else json.loads(self.process.stdout.readline())

    def call(self, tool, /, **arguments):
        return self.send('tools/call', {'name': tool, 'arguments': arguments})['result']

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=30)
        self.process.stdout.close()
        self.process.stderr.close()

class MCPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = Session()
        cls.init = cls.session.send('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
                                                   'clientInfo': {'name': 'test', 'version': '0'}})
        cls.session.send('notifications/initialized', notify=True)

    @classmethod
    def tearDownClass(cls):
        cls.session.close()

    def test_handshake_and_tool_list(self):
        self.assertEqual(self.init['result']['protocolVersion'], '2025-06-18')
        self.assertIn('tools', self.init['result']['capabilities'])
        tools = {t['name']: t for t in self.session.send('tools/list')['result']['tools']}
        for name in ('list_modules', 'validate_preset', 'check_claims', 'compile_plan', 'build_site', 'create_client_site', 'draft_plan'):
            self.assertIn(name, tools)
            self.assertEqual(tools[name]['inputSchema']['type'], 'object')
        self.assertIn('paid', tools['draft_plan']['description'])
        self.assertEqual(self.session.send('ping')['result'], {})

    def test_read_tools(self):
        presets = json.loads(self.session.call('list_presets')['content'][0]['text'])
        self.assertTrue(any(p['slug'] == '258webco' and p['selected'] for p in presets))
        modules = self.session.call('list_modules')['structuredContent']
        self.assertIn('split', modules['hero']['variants'])
        self.assertEqual(self.session.call('get_schema', name='plan')['structuredContent']['type'], 'object')

    def test_validate_preset_reports_codes(self):
        preset = json.loads((ROOT / 'data/presets/agency.json').read_text())
        self.assertFalse(self.session.call('validate_preset', preset=preset).get('isError'))
        preset['pages']['home']['sections'][0]['variant'] = 'nope'
        result = self.session.call('validate_preset', preset=preset)
        self.assertTrue(result['isError'])
        codes = {e['code'] for e in result['structuredContent']['errors']}
        self.assertIn('MODULE_VARIANT_UNKNOWN', codes)
        self.assertIn('SCHEMA_VALUE_INVALID', codes)
        variant_error = next(e for e in result['structuredContent']['errors'] if e['code'] == 'MODULE_VARIANT_UNKNOWN')
        self.assertEqual(variant_error['path'], '/pages/home/sections/0/variant')
        self.assertIn('choose one of:', variant_error['hint'])

        preset['pages']['home']['sections'][0]['variant'] = []
        malformed = self.session.call('validate_preset', preset=preset)
        self.assertTrue(malformed['isError'])
        errors = malformed['structuredContent']['errors']
        self.assertTrue(any(e['code'] == 'SCHEMA_TYPE_INVALID'
                            and e.get('path') == '/pages/home/sections/0/variant' for e in errors))
        self.assertNotIn('MODULE_VARIANT_UNKNOWN', {e['code'] for e in errors})
        self.assertEqual(self.session.send('ping')['result'], {})

    def test_validate_preset_refuses_a_bad_slug(self):
        preset = json.loads((ROOT / 'data/presets/agency.json').read_text())
        for slug in ('Bad Slug', '../x'):
            with self.subTest(slug=slug):
                result = self.session.call('validate_preset', preset=preset, slug=slug)
                self.assertTrue(result['isError'], 'a slug error must not be filtered out')

    def test_compile_plan_and_claims(self):
        registry = json.loads((ROOT / 'data/modules.json').read_text())
        plan = draft_plan.to_planner(json.loads((ROOT / 'evals/recorded/bakery.json').read_text()), registry)
        result = self.session.call('compile_plan', plan=plan)['structuredContent']
        self.assertTrue(result['ok'], result['errors'])
        self.assertEqual(result['slug'], 'rise-crumb-bakery')
        renamed = self.session.call('compile_plan', plan=plan, name='Oven Door Co')['structuredContent']
        self.assertEqual((renamed['slug'], renamed['preset']['name']), ('oven-door-co', 'Oven Door Co'))
        self.assertTrue(renamed['ok'], renamed['errors'])
        self.assertTrue(self.session.call('check_claims', slug='258webco')['structuredContent']['ok'])

    def test_bad_input_is_a_tool_error_not_a_crash(self):
        self.assertTrue(self.session.call('get_preset', slug='../../etc')['isError'])
        self.assertTrue(self.session.call('get_preset')['isError'])
        self.assertIn('error', self.session.send('tools/call', {'name': 'nope', 'arguments': {}}))
        self.assertEqual(self.session.send('no/such/method')['error']['code'], -32601)

    def test_create_client_site_from_preset(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.session.call('create_client_site', destination=str(Path(tmp) / 'copy'), name='Tool Co', preset='contractor')
            self.assertFalse(result.get('isError'), result)
            self.assertTrue((Path(tmp) / 'copy/data/presets/contractor.json').is_file())

    def test_agent_loop_on_a_client_copy(self):
        # Preset object in, every item kept; then facts, build, and status on that copy.
        preset = json.loads((ROOT / 'data/presets/contractor.json').read_text())
        items = next(s['items'] for s in preset['sections'].values() if len(s.get('items', [])) > 1)
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / 'copy'
            bad = {**preset, 'pages': {**preset['pages'], 'home': {**preset['pages']['home'], 'sections': []}}}
            refused = self.session.call('create_client_site', destination=str(copy), name='Agent Co', preset=bad)
            self.assertTrue(refused['isError'])
            self.assertFalse(copy.exists())
            made = self.session.call('create_client_site', destination=str(copy), name='Agent Co', preset=preset)
            self.assertFalse(made.get('isError'), made)
            saved = json.loads((copy / 'data/presets/agent-co.json').read_text())
            self.assertIn(items, [s.get('items') for s in saved['sections'].values()])

            yaml = (copy / 'data/site.yaml').read_text()
            rejected = self.session.call('set_facts', site=str(copy), facts={'hours': 'Mon–Fri', 'email': 'nope'})
            self.assertTrue(rejected['isError'])
            self.assertEqual((copy / 'data/site.yaml').read_text(), yaml, 'a bad value must change nothing')
            self.assertTrue(self.session.call('set_facts', site=str(copy), facts={'colour': 'red'})['isError'])
            done = self.session.call('set_facts', site=str(copy), facts={'email': 'hi@agent.test', 'caption': 'Agent Co'})
            self.assertFalse(done.get('isError'), done)
            self.assertIn('email: "hi@agent.test"', (copy / 'data/site.yaml').read_text())

            state = self.session.call('status', site=str(copy))['structuredContent']
            self.assertEqual(state['project'], 'Agent Co')
            self.assertFalse(state['build_current'], 'facts changed after the build')
            self.assertFalse(self.session.call('build_site', site=str(copy)).get('isError'))
            self.assertTrue(self.session.call('status', site=str(copy))['structuredContent']['build_current'])
            self.assertTrue(self.session.call('status', site=tmp)['isError'])

    def test_mcp_config_starts_the_server(self):
        # The configured command (which prefers the project .venv) must start this server and answer.
        config = json.loads((ROOT / '.mcp.json').read_text())['mcpServers']['website-factory']
        self.assertIn('scripts/mcp_server.py', ' '.join(config['args']))
        hello = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}})
        done = subprocess.run([config['command'], *config['args']], cwd=ROOT, input=hello + '\n', capture_output=True, text=True, timeout=60)
        answer = json.loads(done.stdout.splitlines()[0])
        self.assertEqual(answer['result']['serverInfo']['name'], 'website-factory', done.stderr)

if __name__ == '__main__':
    unittest.main()
