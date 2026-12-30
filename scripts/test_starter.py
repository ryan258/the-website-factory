#!/usr/bin/env python3
"""Focused scaffold isolation and static-check failure-path tests; no network."""
import importlib.util
import html
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/f'{name}.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
scaffold=load('new_site');static=load('check_site');build=load('build')
class StarterTests(unittest.TestCase):
    def test_existing_destination_is_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'existing';dest.mkdir();sentinel=dest/'keep';sentinel.write_text('owner data')
            with self.assertRaises(FileExistsError):scaffold.create(dest,'Test')
            self.assertEqual(sentinel.read_text(),'owner data')
    def test_invalid_name_and_nested_destination_write_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'new'
            with self.assertRaises(ValueError):scaffold.create(dest,'Bad\nname')
            self.assertFalse(dest.exists())
        with self.assertRaises(ValueError):scaffold.create(ROOT/'forbidden-copy','Test')
    def test_long_name_needs_a_short_title_name(self):
        long='Northside Family Dental and Orthodontic Care Group'
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,'short name'):scaffold.create(Path(tmp)/'long',long,'clinic')
            self.assertFalse((Path(tmp)/'long').exists(),'a refused copy leaves nothing behind')
            dest=scaffold.create(Path(tmp)/'short',long,'clinic',short_name='Northside Dental')
            self.assertIn('short_name: "Northside Dental"',(dest/'data/site.yaml').read_text())
            self.assertEqual(sorted(p.name for p in (dest/'static/fonts').iterdir()),['OFL-inter.txt','inter-latin-variable.woff2'],
                             'a copy keeps only the fonts it uses')
            result=subprocess.run(['python3',str(dest/'scripts/build.py')],cwd=dest,env=build.environment(),capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            page=(dest/'public/contact/index.html').read_text()
            self.assertRegex(page,r'<title>Contact — Northside Dental</title>')
            self.assertIn(long,page,'the header and search data keep the full name')
    def test_compiled_preset_can_start_a_client_copy(self):
        # A preset written by from_plan.py is not in any fixed list; the scaffold must accept it.
        with tempfile.TemporaryDirectory() as tmp:
            # A copy of the master stands in for it, so the real data/presets is never written to.
            master=Path(tmp)/'master';master.mkdir()
            for name in (*scaffold.FOLDERS,*scaffold.FILES,'.github','wrangler.toml'):
                (shutil.copytree if (ROOT/name).is_dir() else shutil.copy2)(ROOT/name,master/name)
            (master/'data/presets/zz-compiled-fixture.json').write_text((ROOT/'data/presets/consultant.json').read_text())
            with patch.object(scaffold,'ROOT',master):
                self.assertIn('zz-compiled-fixture',scaffold.available_presets())
                dest=scaffold.create(Path(tmp)/'client','Compiled Client','zz-compiled-fixture')
            self.assertEqual([p.name for p in (dest/'data/presets').iterdir()],['zz-compiled-fixture.json'])
        with self.assertRaises(ValueError):scaffold.create(Path(tempfile.gettempdir())/'never-made','Test','no-such-preset')
    def test_new_instance_build_and_edited_content(self):
        with tempfile.TemporaryDirectory(prefix='starter-fixture-') as tmp:
            dest=scaffold.create(Path(tmp)/'client','Cedar & Stone')
            for excluded in ['.tools','node_modules','.venv','public','resources','reports','.git']:
                self.assertFalse((dest/excluded).exists(),excluded)
            self.assertFalse(list(dest.rglob('__pycache__')))
            self.assertNotIn('97', (dest/'docs/acceptance.md').read_text())
            config=dest/'data/site.yaml';text=config.read_text().replace('#ffc400','#78e3bd');config.write_text(text)
            case=dest/'content/work/fieldwork.md';text=case.read_text().replace('3.8 s','6.2 s').replace('120 KB','92 KB');case.write_text(text)
            env=build.environment()
            result=subprocess.run(['python3',str(dest/'scripts/build.py'),'--base-url','https://example.invalid/client/'],cwd=tmp,env=env,text=True,capture_output=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(static.check((dest/'public').resolve()),[])
            home=(dest/'public/index.html').read_text()
            self.assertIn('Cedar & Stone',html.unescape(home))
            self.assertIn('href=/client/contact/',home)
            self.assertNotIn('TheWebsiteFactory',home)
            self.assertNotIn('edition-toggle',home)
            self.assertNotIn('/js/edition',home)
            self.assertFalse([p.name for p in (dest/'public/css').glob('*') if '258webco' in p.name])
            self.assertIn('/client/fonts/inter-latin-variable.woff2',home)
            css=''.join(p.read_text() for p in (dest/'public/css').glob('*.css'))
            self.assertIn('#78e3bd',css)
            self.assertIn('/client/fonts/inter-latin-variable.woff2',css)
            detail=(dest/'public/work/fieldwork/index.html').read_text()
            self.assertIn('6.2 s',detail);self.assertIn('92 KB',detail)
            contact=(dest/'public/contact/index.html').read_text()
            self.assertIn('disabled',contact);self.assertNotIn('hello@thewebsitefactory.com',contact)
            # Mutate an emitted page to prove the checker catches a broken reference.
            page=dest/'public/index.html';page.write_text(home+'<a href="/client/missing/">broken</a>')
            self.assertTrue(any('missing' in error for error in static.check((dest/'public').resolve())))
    def test_copy_inherits_no_deployment_resources(self):
        with tempfile.TemporaryDirectory(prefix='starter-isolation-') as tmp:
            dest=scaffold.create(Path(tmp)/'client','Cedar & Stone','contractor')
            master=(ROOT/'wrangler.toml').read_text()
            # Whatever the master is configured with today: ids, buckets, addresses, project name.
            secrets={m for m in re.findall(r'(?m)^\s*(?:id|bucket_name|destination_address|ENQUIRY_TO|ENQUIRY_FROM)\s*=\s*"([^"]+)"',master)}
            # The Pages project name is also a preset name the copied README may list, so it
            # only counts as inherited if the copy would deploy to it.
            project=re.search(r'(?m)^name\s*=\s*"([^"]+)"',master).group(1)
            self.assertNotIn(f'"{project}"',(dest/'wrangler.toml').read_text())
            self.assertNotIn(f'--project-name {project}\n',(dest/'docs/cloudflare-setup.md').read_text())
            secrets|=set(re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+',master))
            self.assertTrue(secrets,'the master must actually be configured for this test to mean anything')
            copied=[p for p in dest.rglob('*') if p.is_file() and p.suffix in ('.toml','.md','.json','.yaml')]
            for path in copied:
                text=path.read_text(errors='ignore')
                for secret in secrets:
                    if secret in ('public','true'): continue
                    self.assertNotIn(secret,text,f'{path.relative_to(dest)} carries master value {secret!r}')
            wrangler=(dest/'wrangler.toml').read_text()
            self.assertNotIn('\n[[kv_namespaces]]',wrangler)
            self.assertNotIn('\n[vars]',wrangler)
            self.assertIn('ENQUIRY_ENABLED',wrangler)  # documented, deliberately not set
            site=(dest/'data/site.yaml').read_text()
            self.assertNotIn('Chicago',site,'the master business location must not carry into a copy')
            self.assertIn('organization: {"type": "HomeAndConstructionBusiness"}',site)  # the preset's trade, and nothing else
            guide=(dest/'docs/cloudflare-setup.md').read_text()
            self.assertIn('Cedar & Stone',guide)
            self.assertNotIn('Email Routing',guide)
    def test_copy_gets_client_checks_and_agent_tools(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            dest=scaffold.create(Path(tmp)/'client','Client Checks','clinic')
            scripts=json.loads((dest/'package.json').read_text())['scripts']
            self.assertEqual(scripts['test'],scaffold.CLIENT_TEST)
            for test in scaffold.MASTER_ONLY_TESTS:
                self.assertFalse((dest/'scripts'/test).exists(),test)
                self.assertFalse(any(test in command for command in scripts.values()),test)
            for command in scripts.values():
                for name in re.findall(r'scripts/([\w.-]+)',command):
                    self.assertTrue((dest/'scripts'/name).is_file(),f'npm script needs missing scripts/{name}')
            for kept in ('.mcp.json','requirements-dev.txt','ruff.toml','scripts/mcp_server.py','scripts/handover.py'):
                self.assertTrue((dest/kept).is_file(),kept)
            ci=(dest/'.github/workflows/check.yml').read_text()
            uses=re.findall(r'uses: (\S+)',ci)
            self.assertEqual(len(uses),3)
            self.assertTrue(all(re.fullmatch(r'[\w.-]+/[\w.-]+@[0-9a-f]{40}',u) for u in uses),uses)
            self.assertNotRegex(ci,r'(?i)deploy |wrangler|secrets\.','the client check workflow publishes nothing')
            for name in re.findall(r'scripts/([\w.-]+)',ci):
                self.assertTrue((dest/'scripts'/name).is_file(),f'the CI workflow needs missing scripts/{name}')
    def test_guided_setup_uses_letters_and_confirms_first(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            def answers(*replies):
                queue=list(replies)
                return lambda prompt: queue.pop(0)
            # A wrong letter is asked again; blank keeps the default; nothing exists before "Yes".
            dest=scaffold.guided(answers('Guided Co',str(Path(tmp)/'g'),'Z','clinic','','D','','A'))
            self.assertEqual(json.loads((dest/'data/factory.json').read_text())['preset'],'clinic')
            self.assertIn('link: "#0b5cb5"',(dest/'data/site.yaml').read_text(),'harbor palette')
            self.assertIn('family: "Inter"',(dest/'data/site.yaml').read_text())
            self.assertIsNone(scaffold.guided(answers('Other Co',str(Path(tmp)/'h'),'','','','','B')))
            self.assertFalse((Path(tmp)/'h').exists(),'cancel creates nothing')
            result=subprocess.run(['python3',str(ROOT/'scripts/new_site.py'),'--guided'],input='Half Co\n',text=True,capture_output=True)
            self.assertEqual(result.returncode,1)
            self.assertIn('Nothing was created',result.stderr)
    def test_guided_setup_chooses_and_orders_pages(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            queue=['Paged Co',str(Path(tmp)/'p'),'agency',
                   'home blog',               # not a page of this preset: asked again
                   'home services work',      # drops the required contact page: asked again
                   'home, work, services, contact',  # pricing left out, work moved up
                   '','','A']
            dest=scaffold.guided(lambda prompt: queue.pop(0))
            self.assertEqual(queue,[],'every answer was used')
            preset=json.loads((dest/'data/presets/agency.json').read_text())
            self.assertEqual(list(preset['pages']),['home','work','services','contact'])
            line=next(l for l in (dest/'data/site.yaml').read_text().splitlines() if l.startswith('navigation:'))
            menu=[item['url'] for item in json.loads(line.split(':',1)[1])]
            self.assertEqual(menu,['/','/work/','/services/','/contact/'],'the menu follows the chosen order')
    def test_empty_output_fails(self):
        with tempfile.TemporaryDirectory() as tmp:self.assertTrue(static.check(Path(tmp)))
if __name__=='__main__':unittest.main()
