#!/usr/bin/env python3
"""Focused factory acceptance: real copies, output omission, and invalid configuration."""
import copy
import hashlib
import json
import re
from pathlib import Path
import subprocess
import tempfile
import unittest
import factory
import new_site
import build
import check_site

ROOT=Path(__file__).resolve().parents[1]
MASTER_NAME=json.loads((ROOT/'data/presets'/(json.loads((ROOT/'data/factory.json').read_text())['preset']+'.json')).read_text())['name']

class FactoryTests(unittest.TestCase):
    def command(self, root, *args, ok=True):
        result=subprocess.run(['python3',str(root/'scripts/build.py'),*args],env=build.environment(),capture_output=True,text=True)
        self.assertEqual(result.returncode==0,ok,result.stdout+result.stderr)
        return result
    def test_a_site_yaml_edit_that_cannot_be_made_cleanly_is_refused(self):
        # A missing key used to be a silent no-op, and a blank line inside a block left broken YAML behind.
        from factory import replace_block
        text = 'name: "A"\ncta:\n  label: "Go"\n  heading: "Hi"\ntheme:\n  accent: "#fff"\n'
        self.assertEqual(replace_block(text, 'cta', {'label': 'New'}), 'name: "A"\ncta: {"label": "New"}\ntheme:\n  accent: "#fff"\n')
        with self.assertRaisesRegex(ValueError, 'exactly one top-level "social:"'):
            replace_block(text, 'social', {})
        with self.assertRaisesRegex(ValueError, 'blank line inside the "cta:" block'):
            replace_block(text.replace('  heading', '\n  heading'), 'cta', {})

    def test_a_header_set_twice_for_one_address_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            headers=Path(tmp)/'_headers'
            headers.write_text("/*\n  Cache-Control: max-age=0\n/css/*\n  Cache-Control: immutable\n/js/*\n  ! Cache-Control\n  Cache-Control: immutable\n/x/\n  X-Robots-Tag: noindex\n")
            self.assertEqual(check_site.joined_headers(headers),['_headers: /css/* sets cache-control on top of the /* value; put "! cache-control" first in that block'])
        self.assertEqual(check_site.joined_headers(ROOT/'static/_headers'),[])

    def test_preview_sends_the_site_wide_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/'_headers').write_text("/*\n  X-Frame-Options: DENY\n  Content-Security-Policy: default-src 'self'; form-action 'self' https://forms.example\n/css/*\n  Cache-Control: immutable\n")
            self.assertEqual(build.site_headers(tmp),{'X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'self'; form-action 'self' https://forms.example"})
            self.assertEqual(build.site_headers(Path(tmp)/'missing'),{})
        self.assertIn('Content-Security-Policy',build.site_headers(ROOT/'static'))
    def test_tone_colors_have_one_source(self):
        import re
        tones=json.loads((ROOT/'data/tones.json').read_text())
        scss=(ROOT/'assets/scss/abstracts/_variables.scss').read_text()
        sass_map=dict(re.findall(r'"(\w+)":\s*(#[0-9a-fA-F]{6})',re.search(r'\$tones:\s*\(([^)]*)\)',scss).group(1)))
        self.assertEqual(sass_map,tones,'$tones in _variables.scss must match data/tones.json')
    def test_presets_build_at_root_and_subpath(self):
        with tempfile.TemporaryDirectory(prefix='factory-presets-') as tmp:
            for slug in ('agency','contractor','construction','consultant','local-service','clinic','restaurant','nonprofit'):
                with self.subTest(preset=slug):
                    dest=new_site.create(Path(tmp)/slug,'Review Studio',slug)
                    self.assertEqual(factory.validate(dest),[])
                    self.assertFalse((dest/'content/site-kit').exists())
                    self.assertEqual(len(list((dest/'data/presets').glob('*.json'))),1)
                    for prefix in ('/','/client/'):
                        self.command(dest,'--base-url','https://example.invalid'+prefix)
                        output=dest/'public'
                        self.assertEqual(check_site.check(output.resolve()),[])
                        self.assertFalse((output/'site-kit/index.html').exists())
                        home=(output/'index.html').read_text()
                        self.assertNotIn('site-kit/',home)
                        self.assertNotIn(MASTER_NAME,home)
                        self.assertNotIn('<title>Home —',home,'a search result titled "Home" says nothing')
                        original_name=json.loads((ROOT/'data/presets'/f'{slug}.json').read_text())['name']
                        for page in output.rglob('*.html'):
                            self.assertNotIn(original_name,page.read_text(),str(page))
                        self.assertIn('Review Studio',home)
                        contact=(output/'contact/index.html').read_text()
                        self.assertIn('disabled',contact)
                        self.assertIn('hello@example.invalid',contact)
                        if slug not in ('agency', 'construction'):
                            self.assertFalse((output/'work/index.html').exists())
                            self.assertNotIn('/work/',home)
                        if slug!='agency':
                            self.assertFalse((output/'pricing/index.html').exists())
                            self.assertNotIn('/pricing/',(output/'sitemap.xml').read_text())
                            self.assertNotIn('Website design',contact)
    def test_removed_page_and_module_disappear_on_rebuild(self):
        with tempfile.TemporaryDirectory(prefix='factory-remove-') as tmp:
            dest=new_site.create(Path(tmp)/'client','Review Studio','agency')
            self.command(dest)
            path=dest/'data/presets/agency.json';profile=json.loads(path.read_text())
            profile['pages'].pop('pricing')
            sections=[s for s in profile['pages']['home']['sections'] if s['module']!='process']
            profile['pages']['home']['sections']=sections
            # Reorder actual sections and give the remaining copy a distinctive test marker.
            def position(module): return next(i for i,s in enumerate(sections) if s['module']==module)
            services,work=position('services'),position('work')
            sections[services],sections[work]=sections[work],sections[services]
            profile['sections'][sections[work]['content']]['title']='Selected services marker'
            path.write_text(json.dumps(profile))
            self.command(dest)
            output=dest/'public';home=(output/'index.html').read_text()
            self.assertFalse((output/'pricing/index.html').exists())
            self.assertNotIn('/pricing/',(output/'sitemap.xml').read_text())
            self.assertNotIn('data-module=process',home)
            self.assertLess(home.index('data-module=work'),home.index('data-module=services'))
            self.assertIn('Selected services marker',home)
            self.assertEqual(check_site.check(output.resolve()),[])
    def test_configuration_errors_fail_before_output_changes(self):
        with tempfile.TemporaryDirectory(prefix='factory-invalid-') as tmp:
            dest=new_site.create(Path(tmp)/'client','Review Studio','agency')
            self.command(dest)
            output=dest/'public/index.html';digest=hashlib.sha256(output.read_bytes()).hexdigest()
            path=dest/'data/presets/agency.json';original=json.loads(path.read_text())
            mutations=[lambda p:p['pages']['home']['sections'][1].update(module='unknown'),
                       lambda p:p['pages']['home']['sections'][1].update(variant='unknown'),
                       lambda p:p['sections']['services'].pop('items'),
                       lambda p:p['pages'].pop('work'),
                       lambda p:p['sections']['hero']['action'].update(url='/absent/'),
                       lambda p:p['sections']['hero']['action'].update(url='javascript:alert(1)'),
                       lambda p:p['pages']['home']['sections'].reverse()]
            for mutate in mutations:
                profile=copy.deepcopy(original);mutate(profile);path.write_text(json.dumps(profile))
                self.command(dest,ok=False)
                self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(),digest)
    def test_workshop_omitted_and_rebuild_removes_old_routes(self):
        with tempfile.TemporaryDirectory(prefix='factory-workshop-') as tmp:
            source=Path(tmp)/'source'
            import shutil
            shutil.copytree(ROOT,source,ignore=shutil.ignore_patterns('public','public-workshop','resources','reports','__pycache__','.tools','node_modules','.venv'))
            self.command(source)
            storefront=(source/'public/index.html').read_bytes()
            configuration=(source/'data/factory.json').read_bytes()
            self.command(source,'--workshop','--base-url','https://example.invalid/internal/')
            self.assertTrue((source/'public-workshop/site-kit/index.html').exists())
            self.assertEqual((source/'public/index.html').read_bytes(),storefront)
            self.assertEqual((source/'data/factory.json').read_bytes(),configuration)
            self.assertNotIn('site-kit/',(source/'public-workshop/index.html').read_text())
            self.command(source,'--workshop','--destination','public',ok=False)
            path=source/'data/factory.json';config=json.loads(path.read_text());config['workshop']=True;path.write_text(json.dumps(config))
            self.command(source)
            self.assertTrue((source/'public/site-kit/index.html').exists())
            self.assertNotIn('site-kit',(source/'public/sitemap.xml').read_text())
            path=source/'data/factory.json';config=json.loads(path.read_text());config['workshop']=False;path.write_text(json.dumps(config))
            self.command(source)
            self.assertFalse((source/'public/site-kit/index.html').exists())
            self.assertNotIn('site-kit',(source/'public/index.html').read_text())
    def test_scaffold_rejects_unknown_preset_without_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'client'
            with self.assertRaises(ValueError):new_site.create(dest,'Test','absent')
            self.assertFalse(dest.exists())
    def test_output_reconciliation_preserves_unknown_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'source';source.mkdir();(source/'index.html').write_text('new')
            dest=Path(tmp)/'output';dest.mkdir();(dest/'notes.txt').write_text('owner notes')
            (dest/'old.html').write_text('unknown page')
            with self.assertRaises(ValueError):build.publish_output(source,dest)
            self.assertEqual((dest/'old.html').read_text(),'unknown page')
            self.assertEqual((dest/'notes.txt').read_text(),'owner notes')
            self.assertFalse((dest/'index.html').exists())
    def test_refused_output_keeps_files_that_only_look_temporary(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'source';source.mkdir();(source/'index.html').write_text('new')
            dest=Path(tmp)/'output';dest.mkdir();(dest/'index.html').write_text('owner page')
            (dest/'notes.tmp.txt').write_text('owner notes');(dest/'index.html.tmp.123').write_text('leftover')
            with self.assertRaises(ValueError):build.publish_output(source,dest)
            self.assertEqual((dest/'notes.tmp.txt').read_text(),'owner notes')
            self.assertTrue((dest/'index.html.tmp.123').exists(),'a refused build changes nothing')
    def test_successful_output_removes_only_owned_leftovers(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'source';source.mkdir();(source/'index.html').write_text('new')
            dest=Path(tmp)/'output';dest.mkdir()
            (dest/'notes.tmp.txt').write_text('owner notes');(dest/'index.html.tmp.123').write_text('leftover')
            build.publish_output(source,dest)
            self.assertEqual((dest/'notes.tmp.txt').read_text(),'owner notes')
            self.assertFalse((dest/'index.html.tmp.123').exists())
    def test_output_reconciliation_refuses_untracked_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'source';source.mkdir();(source/'index.html').write_text('new')
            dest=Path(tmp)/'output';dest.mkdir();(dest/'old.js').write_text('console.log(1)')
            with self.assertRaises(ValueError) as caught:build.publish_output(source,dest)
            self.assertIn('old.js: untracked JS would remain',str(caught.exception))
    def test_parent_file_conflict_leaves_destination_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);source=tmp/'source';(source/'z-assets').mkdir(parents=True)
            (source/'index.html').write_text('new');(source/'z-assets/main.css').write_text('body{}')
            dest=tmp/'output';dest.mkdir();(dest/'z-assets').write_text('owner file')
            before={p:p.read_bytes() for p in dest.rglob('*') if p.is_file()}
            with self.assertRaises(ValueError) as caught:build.publish_output(source,dest)
            self.assertIn('exists as a file, not a directory',str(caught.exception))
            self.assertEqual({p:p.read_bytes() for p in dest.rglob('*') if p.is_file()},before)
            self.assertFalse((dest/'index.html').exists())
            self.assertFalse((dest/'.factory-build.json').exists())
    def test_interrupted_publication_leaves_an_owned_recoverable_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);source=tmp/'source';source.mkdir()
            for name in ('a.html','b.html','c.html'):(source/name).write_text(name)
            dest=tmp/'output'
            import shutil as shutil_module
            original=shutil_module.copy2;copied=[]
            def fail_after_one(src,target,*args,**kwargs):
                if len(copied)>=1:raise OSError('device full')
                copied.append(target);return original(src,target,*args,**kwargs)
            build.shutil.copy2=fail_after_one
            try:
                with self.assertRaises(OSError):build.publish_output(source,dest)
            finally:
                build.shutil.copy2=original
            manifest=json.loads((dest/'.factory-build.json').read_text())
            landed={p.name for p in dest.glob('*.html')}
            self.assertEqual(set(manifest),landed,'the manifest must describe exactly what landed')
            for name,digest in manifest.items():
                self.assertEqual(build.digest(dest/name),digest)
            # A rerun now owns the partial output and completes it instead of refusing it.
            build.publish_output(source,dest)
            self.assertEqual({p.name for p in dest.glob('*.html')},{'a.html','b.html','c.html'})
    def test_interrupted_overwrite_preserves_intact_file_and_recovers(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);source=tmp/'source';source.mkdir()
            (source/'a.html').write_text('initial-a')
            dest=tmp/'output'
            build.publish_output(source, dest)
            self.assertEqual((dest/'a.html').read_text(), 'initial-a')
            (source/'a.html').write_text('updated-a')
            import shutil
            original=shutil.copy2
            def fail_mid_copy(src, target, *args, **kwargs):
                Path(target).write_bytes(b'partial')
                raise OSError('power cut')
            build.shutil.copy2=fail_mid_copy
            try:
                with self.assertRaises(OSError):build.publish_output(source, dest)
            finally:
                build.shutil.copy2=original
            self.assertEqual((dest/'a.html').read_text(), 'initial-a')
            build.publish_output(source, dest)
            self.assertEqual((dest/'a.html').read_text(), 'updated-a')
    def test_concurrent_build_raises_locked_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);source=tmp/'source';source.mkdir();(source/'a.html').write_text('a')
            dest=tmp/'output'
            from output_lock import locked_output
            with locked_output(dest):
                with self.assertRaises(ValueError) as caught:
                    build.publish_output(source, dest)
                self.assertIn('locked by another build process', str(caught.exception))
                self.assertFalse(dest.exists(), 'locking must not create generated output')
            build.publish_output(source, dest)
            self.assertEqual((dest/'a.html').read_text(), 'a', 'the lock must be released')

    def test_planner_budget_is_bounded_and_workshop_only(self):
        import base64
        import random
        payload = base64.b64encode(random.Random(0).randbytes(16000)).decode()
        cases = [('workflow.hash.js', True, 12000, False),
                 ('workflow.hash.js', True, 21000, True),
                 ('workflow.hash.js', False, 12000, True),
                 ('contact.hash.js', True, 12000, True)]
        for name, workshop, length, rejected in cases:
            with self.subTest(name=name, workshop=workshop, length=length), tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp)
                (output/'index.html').write_text('<h1>Budget fixture</h1>')
                (output/'js').mkdir()
                (output/'js'/name).write_text(f'const fixture="{payload[:length]}";')
                if workshop:
                    (output/'site-kit').mkdir()
                    (output/'site-kit/index.html').write_text('<h1>Workshop fixture</h1>')
                errors = check_site.check(output, noindex=True, contact_required=False)
                budget_errors = [e for e in errors if 'compressed bundle exceeds' in e]
                self.assertEqual(bool(budget_errors), rejected, budget_errors)

    def test_output_reconciliation_refuses_unowned_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'source';source.mkdir();(source/'index.html').write_text('new')
            def fresh(setup):
                dest=Path(tempfile.mkdtemp(dir=tmp));setup(dest);return dest
            # An owner edit to a previously generated file that this build emits again.
            def edited(dest):
                (dest/'index.html').write_text('owner edit')
                (dest/'.factory-build.json').write_text(json.dumps({'index.html':hashlib.sha256(b'old').hexdigest()}))
            # A file never tracked by the factory sitting where generated output would land.
            untracked=lambda dest:(dest/'index.html').write_text('owner page')
            # A directory occupying a generated file path.
            collision=lambda dest:(dest/'index.html').mkdir()
            symlinked=lambda dest:(dest/'.factory-build.json').symlink_to(Path(tmp)/'sibling.json')
            (Path(tmp)/'sibling.json').write_text('owner data')
            for setup in (edited,untracked,collision,symlinked):
                with self.subTest(setup=setup):
                    dest=fresh(setup);before={p:p.read_bytes() for p in dest.rglob('*') if p.is_file()}
                    with self.assertRaises(ValueError):build.publish_output(source,dest)
                    self.assertEqual({p:p.read_bytes() for p in dest.rglob('*') if p.is_file()},before)
                    self.assertEqual((Path(tmp)/'sibling.json').read_text(),'owner data')
            # A clean destination still publishes, and an unchanged rebuild is accepted.
            dest=Path(tmp)/'clean';build.publish_output(source,dest);build.publish_output(source,dest)
            self.assertEqual((dest/'index.html').read_text(),'new')
    def test_site_name_must_match_selected_preset(self):
        with tempfile.TemporaryDirectory(prefix='factory-identity-') as tmp:
            dest=new_site.create(Path(tmp)/'client','Review Studio','contractor')
            site=dest/'data/site.yaml';site.write_text(site.read_text().replace('name: "Review Studio"','name: "Some Other Studio"',1))
            self.assertTrue(any('must match the selected preset' in e for e in factory.validate(dest)))
    def test_checker_rejects_files_from_other_sites(self):
        with tempfile.TemporaryDirectory(prefix='factory-origin-') as tmp:
            page=Path(tmp)/'index.html'
            page.write_text('<title>T</title><meta name="description" content="D"><link rel="canonical" href="https://example.invalid/">'
                            '<h1>H</h1><script src="https://tracker.example.com/t.js"></script>')
            self.assertTrue(any('another site' in e for e in check_site.check(Path(tmp),noindex=False)))
    def _construction_copy(self, tmp, edit=None):
        """A client copy made from the construction preset, optionally with the preset edited first."""
        import shutil
        dest=Path(tmp)/'copy'
        shutil.copytree(ROOT,dest,ignore=shutil.ignore_patterns('public','public-workshop','resources','reports',
                                                                '__pycache__','.tools','node_modules','.venv','.git'))
        if edit:
            source=dest/'data/presets/construction.json'
            profile=json.loads(source.read_text());edit(profile)
            source.write_text(json.dumps(profile,indent=2)+'\n')
        factory.apply_preset(dest,'construction','Fixture Earthworks')
        return dest

    def test_retained_detail_pages_keep_their_images(self):
        # Removing card images from the preset must not delete artwork that a retained detail
        # page still renders; Hugo failed on the nil resource after validation had passed.
        def strip_card_images(profile):
            for section in profile['sections'].values():
                if isinstance(section,dict):
                    for item in section.get('items') or []:
                        if isinstance(item,dict): item.pop('image',None); item.pop('imageAlt',None)
        with tempfile.TemporaryDirectory(prefix='factory-assets-') as tmp:
            dest=self._construction_copy(tmp,strip_card_images)
            missing=[]
            for page in (dest/'content').rglob('*.md'):
                found=re.search(r'^image:\s*"([^"]+)"',page.read_text(),re.M)
                if found and not (dest/'assets'/found.group(1)).is_file():
                    missing.append(f'{page.relative_to(dest)} -> {found.group(1)}')
            self.assertEqual(missing,[],'retained pages must keep the images they render')

    def test_detail_pages_survive_action_and_markdown_links(self):
        # A detail page reached only from a section action, or from a Markdown link in another
        # retained page, is still a dependency.
        def link_without_items(profile):
            for section in profile['sections'].values():
                if isinstance(section,dict):
                    for item in section.get('items') or []:
                        if isinstance(item,dict): item.pop('url',None)
            profile['sections']['cta']['action']={'label':'Septic systems','url':'/services/septic-systems/'}
            profile['sections']['intro-services']['body']='See [land clearing](/services/land-clearing/).'
        with tempfile.TemporaryDirectory(prefix='factory-links-') as tmp:
            dest=self._construction_copy(tmp,link_without_items)
            kept={page.stem for page in (dest/'content/services').glob('*.md')}
            self.assertIn('septic-systems',kept,'an action-only link must retain its target')
            self.assertIn('land-clearing',kept,'a Markdown link must retain its target')

    def test_client_copy_keeps_the_presets_own_descriptions(self):
        # head.html, llms.txt and the sitemap all read these; generated sample wording used to
        # overwrite the editorial description the preset actually defined.
        with tempfile.TemporaryDirectory(prefix='factory-meta-') as tmp:
            dest=self._construction_copy(tmp)
            profile=json.loads((ROOT/'data/presets/construction.json').read_text())
            for key,page in profile['pages'].items():
                path=dest/'content'/('_index.md' if key=='home' else f'{key}/_index.md')
                self.assertEqual(json.loads(path.read_text())['description'],page['description'],key)
            self.assertIn(profile['description'],(dest/'data/site.yaml').read_text())

if __name__=='__main__': unittest.main()
