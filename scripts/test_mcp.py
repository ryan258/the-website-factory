#!/usr/bin/env python3
"""The MCP server speaks JSON-RPC over stdio and its tools answer correctly."""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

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
        hints = {name: tool['annotations'] for name, tool in tools.items()}
        self.assertEqual({n for n, h in hints.items() if not h['readOnlyHint']},
                         {'build_site', 'create_client_site', 'set_facts', 'stage_site', 'draft_plan'})
        self.assertEqual({n for n, h in hints.items() if h['destructiveHint']}, {'build_site', 'set_facts', 'stage_site'},
                         'these replace something that was there; the others only add')
        self.assertEqual({n for n, h in hints.items() if h['openWorldHint']}, {'stage_site', 'draft_plan'})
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

    def test_a_broken_neighbour_never_makes_a_preset_look_valid(self):
        # factory.validate stops at a file it cannot read, before it reaches the preset that was asked about.
        import factory
        broken = ['/site/data/presets/other.json: not valid JSON (line 1)']
        shaped = [factory.Issue('other: $.pages: expected object', 'PRESET_SHAPE_INVALID')]
        for stopped in (broken, shaped):
            with self.subTest(stopped=stopped), patch.object(factory, 'validate', return_value=stopped):
                self.assertEqual(factory.candidate_errors('mine', {}), stopped)
        ordinary = [factory.Issue('other: $.pages.home: missing title', 'PRESET_SHAPE_INVALID'),
                    'data/site.yaml font.family must be a plain font name',
                    factory.Issue('other/home: link to omitted page /x/', 'CONTENT_LINK_INVALID'),
                    factory.Issue('mine-too/home: title and description required', 'PAGE_METADATA_MISSING')]
        with patch.object(factory, 'validate', return_value=ordinary):
            self.assertEqual(factory.candidate_errors('mine', {}), [], 'another preset\'s own mistakes are not this one\'s')
        with patch.object(factory, 'validate', return_value=broken):
            preset = json.loads((ROOT / 'data/presets/clinic.json').read_text())
            import mcp_server
            self.assertFalse(mcp_server.validate_preset(preset, 'clinic')['ok'])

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
        self.assertTrue(self.session.call('validate_preset', preset={**preset, 'contact_form': {'colour': 'red'}})['isError'])
        preset['contact_form'] = {'heading': 'Plan your build', 'budget_label': 'Job size', 'budgets': ['Small', 'Large'],
                                  'submit': 'Send job request', 'company_help': 'Your firm, if any.'}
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
            synced = json.loads((copy / 'data/presets/agent-co.json').read_text())['sections']['contact']['items']
            self.assertIn({'title': 'Email', 'text': 'hi@agent.test'}, synced)

            state = self.session.call('status', site=str(copy))['structuredContent']
            self.assertEqual(state['project'], 'Agent Co')
            self.assertFalse(state['build_current'], 'facts changed after the build')
            # No owner review yet: one word, not every field, and the next step is the open placeholders.
            self.assertEqual((state['owner_review'], state['changed_fields']), ('none yet', []))
            self.assertEqual(state['next_action'], './wf open')
            self.assertFalse(self.session.call('build_site', site=str(copy)).get('isError'))
            rebuilt = self.session.call('status', site=str(copy))['structuredContent']
            self.assertTrue(rebuilt['build_current'])
            self.assertIn('To be confirmed', rebuilt['next_action'])
            page = (copy / 'public/contact/index.html').read_text()
            for text in ('Plan your build', 'Job size', '<option>Large</option>', 'Send job request', 'Your firm, if any.'):
                self.assertIn(text, page)
            self.assertNotIn('Budget range', page)
            self.assertTrue(self.session.call('status', site=tmp)['isError'])

    def test_site_tools_run_only_in_copies_this_factory_made(self):
        # The tools run the scripts they find in `site`, so a folder from anywhere else must be refused before that.
        import new_site
        with tempfile.TemporaryDirectory() as tmp:
            made = new_site.create(Path(tmp) / 'copy', 'Seal Co', 'consultant')
            self.assertEqual(self.session.call('status', site=str(made))['structuredContent']['project'], 'Seal Co')
            ran, other = Path(tmp) / 'ran', Path(tmp) / 'download'
            for folder in ('data', 'scripts'):
                (other / folder).mkdir(parents=True)
            (other / 'data/site.yaml').write_text('email: a@b.example\n')
            for script in ('wf.py', 'build.py', 'check_site.py'):
                (other / 'scripts' / script).write_text(f'open({str(ran)!r}, "w")\n')
            # The last one is a real copy's own receipt, carried to another folder.
            for receipt in ('{}', '[]', 'not JSON', (made / 'scripts/scaffold-origin.json').read_text()):
                (other / 'scripts/scaffold-origin.json').write_text(receipt)
                for tool, more in (('build_site', {}), ('check_site', {}), ('status', {}), ('set_facts', {'facts': {'email': 'c@d.example'}})):
                    with self.subTest(tool=tool, receipt=receipt[:20]):
                        refused = self.session.call(tool, site=str(other), **more)
                        self.assertTrue(refused.get('isError'))
                        self.assertIn('is not a copy this factory made', refused['content'][0]['text'])
            self.assertFalse(ran.exists(), 'nothing in that folder was run')
            self.assertEqual((other / 'data/site.yaml').read_text(), 'email: a@b.example\n')

    def test_a_client_copy_never_inherits_the_switch(self):
        # The guide has a person add WF_ALLOW to .mcp.json for one job. A copy made that day must not carry paid drafting with it.
        import new_site
        on = json.dumps({'mcpServers': {'website-factory': {'command': 'sh', 'env': {'WF_ALLOW': 'stage draft', 'KEEP': '1'}},
                                        'other': {'command': 'x', 'env': {'WF_ALLOW': 'draft'}}}})
        servers = json.loads(new_site.without_switches(on))['mcpServers']
        self.assertEqual(servers, {'website-factory': {'command': 'sh', 'env': {'KEEP': '1'}}, 'other': {'command': 'x'}})
        self.assertNotIn('WF_ALLOW', (ROOT / '.mcp.json').read_text(), 'the switch is for one job: never commit it')
        with tempfile.TemporaryDirectory() as tmp, patch.object(new_site, 'without_switches', return_value='{"cleaned": true}\n'):
            copy = new_site.create(Path(tmp) / 'client', 'Switch Co', 'contractor')
            self.assertEqual((copy / '.mcp.json').read_text(), '{"cleaned": true}\n', 'every new copy goes through it')

    def test_staging_and_paid_drafting_wait_for_a_person_to_switch_them_on(self):
        # In this process with stand-ins: if the switch ever breaks, this test must not deploy or spend.
        import mcp_server
        import stage

        def call(tool, **arguments):
            return mcp_server.handle({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': tool, 'arguments': arguments}})['result']
        with patch.object(stage, 'stage', return_value={'ok': True}) as staged, \
                patch.object(draft_plan, 'draft', return_value={'ok': True}) as drafted, patch.dict(os.environ):
            os.environ.pop('WF_ALLOW', None)
            for tool, arguments in (('stage_site', {}), ('draft_plan', {'brief': 'A bakery.'})):
                refused = call(tool, **arguments)
                self.assertTrue(refused.get('isError'), tool)
                self.assertIn('WF_ALLOW', refused['content'][0]['text'])
            os.environ['WF_ALLOW'] = 'stage'
            self.assertFalse(call('stage_site').get('isError'))
            self.assertTrue(call('draft_plan', brief='A bakery.').get('isError'), 'each has its own switch')
            staged.assert_called_once()
            drafted.assert_not_called()
            os.environ['WF_ALLOW'] = 'stage draft'
            self.assertFalse(call('draft_plan', brief='A bakery.').get('isError'))
            drafted.assert_called_once()

    def test_stage_builds_a_noindex_static_worker_on_a_studio_subdomain(self):
        # Stand-ins for Wrangler, DNS and the register: the tests never deploy, and never touch reports/staging.json.
        import new_site
        import stage
        with tempfile.TemporaryDirectory() as tmp:
            record, register = Path(tmp) / 'calls.json', Path(tmp) / 'staging.json'
            fake = Path(tmp) / 'wrangler.py'
            fake.write_text('import json, pathlib, sys\n'
                            'path = pathlib.Path(sys.argv[3]); config = json.loads(path.read_text())\n'
                            'out = path.parent / config["assets"]["directory"]\n'
                            'files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())\n'
                            'pages = [p.read_text() for p in out.rglob("index.html")]\n'
                            'extra = dict(headers=(out / "_headers").read_text(), ignore=(out / ".assetsignore").read_text())\n'
                            f'pathlib.Path({str(record)!r}).write_text(json.dumps(dict(args=sys.argv[1:], config=config, '
                            'files=files, pages=pages, **extra)))\n')

            def run(*args, wrangler=(sys.executable, str(fake)), in_use=False):
                out, err = io.StringIO(), io.StringIO()
                with patch.object(stage, 'WRANGLER', list(wrangler)), patch.object(stage, 'REGISTER', register), \
                        patch.object(stage, 'in_use', return_value=in_use), \
                        contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    return stage.main([str(a) for a in args]), out.getvalue(), err.getvalue()

            code, said, problems = run()
            self.assertEqual(code, 0, problems)
            call = json.loads(record.read_text())
            self.assertEqual(call['args'][:2], ['deploy', '--config'])
            self.assertEqual(call['config']['name'], 'stage-258webco')
            self.assertEqual(call['config']['routes'], [{'pattern': '258webco.258webco.com', 'custom_domain': True}])
            self.assertFalse(call['config']['workers_dev'])
            self.assertNotIn('main', call['config'], 'staging is static files only')
            self.assertIn('X-Robots-Tag: noindex', call['headers'])
            # Cloudflare keeps one rule per path, the last, so a second /* block would drop every security header.
            self.assertEqual(re.findall(r'(?m)^/\*[ \t]*$', call['headers']), ['/*'])
            everywhere = re.search(r'(?m)^/\*[ \t]*\n((?:[ \t]+.*\n?)+)', call['headers']).group(1)
            for header in ('X-Robots-Tag: noindex', 'Content-Security-Policy:', 'Strict-Transport-Security:', 'X-Frame-Options:'):
                self.assertIn(header, everywhere)
            self.assertIn('.*', call['ignore'].split())
            self.assertTrue(call['pages'])
            for page in call['pages']:
                self.assertIn('noindex', page)
                self.assertNotIn('data-enabled=true', page)
            self.assertIn('https://258webco.258webco.com/', said)
            self.assertEqual(json.loads(register.read_text()), {'258webco': str(ROOT)})
            # A public link with unreviewed words: a claim nobody confirmed stops it, and a wanted draft is labelled.
            copy = new_site.create(Path(tmp) / 'client', 'Stage Co', 'consultant').resolve()
            preset = copy / 'data/presets/consultant.json'
            data = json.loads(preset.read_text())
            data['pages']['home']['description'] = 'The best consultants, open 24/7.'
            preset.write_text(json.dumps(data))
            record.unlink()
            code, _, problems = run(copy)
            self.assertEqual(code, 1, problems)
            self.assertIn('not confirmed', problems)
            code, _, problems = run(copy, '--draft', in_use=True)
            self.assertEqual(code, 1)
            self.assertIn('already in use', problems)
            self.assertFalse(record.exists(), 'nothing was sent to Cloudflare')
            code, _, problems = run(copy, '--draft', wrangler=(sys.executable, '-c', 'raise SystemExit("not logged in")'))
            self.assertEqual(code, 1)
            self.assertIn('not logged in', problems)
            self.assertNotIn('stage-co', json.loads(register.read_text()), 'the list names only what was published')
            code, _, problems = run(copy, '--draft', '--replace', in_use=True)
            self.assertEqual(code, 0, problems)
            pages = json.loads(record.read_text())['pages']
            self.assertTrue(pages and all('Draft for review.' in page for page in pages))
            self.assertEqual(json.loads(register.read_text())['stage-co'], str(copy))
        tools = {t['name']: t for t in self.session.send('tools/list')['result']['tools']}
        self.assertTrue(tools['stage_site']['annotations']['openWorldHint'])
        self.assertNotIn('replace', tools['stage_site']['inputSchema']['properties'], 'only a person may take over an address')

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
