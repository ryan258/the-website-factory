"""Targeted contracts for the eight added families and their planner round trips, and the field
contract of every section type, checked against what its templates print."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import build
import mcp_server
import new_site
import schemas

ROOT = Path(__file__).resolve().parents[1]
ADDITIONS = ('announcements', 'booking', 'delivery', 'access', 'eligibility',
             'downloads', 'specifications', 'updates')


class ComponentExpansionTests(unittest.TestCase):
    def setUp(self):
        self.registry = json.loads((ROOT / 'data/modules.json').read_text())
        self.examples = json.loads((ROOT / 'data/examples.json').read_text())

    def test_each_layout_validates_and_survives_plan_compilation(self):
        for key in ADDITIONS:
            module = self.registry[key]
            self.assertEqual(len(set(module['variants'])), 3)
            for variant in module['variants']:
                with self.subTest(module=key, layout=variant):
                    plan = {'name': 'Component fixture', 'pages': [
                        {'name': 'Home', 'sections': [
                            {'kind': 'hero', 'variant': 'centered',
                             'contentVersion': 1, 'content': self.examples['hero']},
                            {'kind': module['name'], 'variant': variant,
                             'contentVersion': 1, 'content': self.examples[key]}]},
                        {'name': 'Services', 'sections': [
                            {'kind': 'hero', 'variant': 'compact',
                             'contentVersion': 1, 'content': self.examples['hero']}]},
                        {'name': 'Contact', 'sections': [
                            {'kind': 'hero', 'variant': 'compact',
                             'contentVersion': 1, 'content': self.examples['hero']}]}]}
                    result = mcp_server.compile_plan(plan)
                    self.assertTrue(result['ok'], result.get('errors'))
                    section = result['preset']['pages']['home']['sections'][1]
                    self.assertEqual((section['module'], section['variant']), (key, variant))
                    self.assertEqual(result['preset']['sections'][section['content']], self.examples[key])

    def test_structured_requirements_are_enforced(self):
        shape = schemas.generated()['preset.schema.json']
        for key in ADDITIONS:
            for field in self.registry[key].get('item_required', []):
                with self.subTest(module=key, field=field):
                    content = deepcopy(self.examples[key])
                    del content['items'][0][field]
                    errors = schemas.validate(content, shape['$defs'][f'content-{key}'], shape)
                    self.assertTrue(any(f'missing {field}' in error for error in errors), errors)


class FieldContractTests(unittest.TestCase):
    def test_the_factory_presets_use_only_declared_fields(self):
        """An undeclared field here is a typo or a lost sentence. A client copy may add its own."""
        registry = json.loads((ROOT / 'data/modules.json').read_text())
        blocks = [('examples', key, content) for key, content in json.loads((ROOT / 'data/examples.json').read_text()).items()]
        for path in sorted((ROOT / 'data/presets').glob('*.json')):
            preset = json.loads(path.read_text())
            blocks += [(path.stem, spec['module'], preset['sections'][spec['content']])
                       for page in preset['pages'].values() for spec in page['sections']]
        for where, key, content in blocks:
            module = registry[key]
            with self.subTest(preset=where, module=key):
                self.assertLessEqual(set(content), {*module['required'], *module['optional']})
                for item in content.get('items', []):
                    self.assertLessEqual(set(item), {'title', 'text', *module.get('item_required', []), *module.get('item_optional', [])})

    def test_every_section_prints_exactly_the_fields_it_declares(self):
        """A field data/modules.json forgets is hidden from every author, and one it invents is copy
        nobody sees. Every type is rendered in every layout with every known field set."""
        registry = json.loads((ROOT / 'data/modules.json').read_text())
        image = 'images/common-ground.png'  # an image prints no text, so its alt text stands for it (and for hero art)
        unmarked = {'items', 'art', 'image', 'group'}
        declared = {key: ({*m['required'], *m['optional']} - unmarked,
                          ({'title', 'text', *m.get('item_required', []), *m.get('item_optional', [])} - unmarked)
                          if 'items' in m['required'] else set()) for key, m in registry.items()}
        tops, inners = (set().union(*(pair[i] for pair in declared.values())) for i in (0, 1))

        def filled(fields, mark):
            shapes = {'action': dict(label=mark('action'), url='/contact/'), 'secondary': dict(label=mark('secondary'), url='/contact/'),
                      'services': [mark('services')], 'bullets': [mark('bullets')], 'url': f'https://example.com/{mark("url")}'}
            return {field: shapes.get(field, mark(field)) for field in fields}

        with tempfile.TemporaryDirectory() as temporary:
            root = new_site.create(Path(temporary) / 'client', 'Contract Co', 'agency')
            path = root / 'data/presets/agency.json'
            preset = json.loads(path.read_text())
            specs = []
            for key, module in registry.items():
                for variant in module['variants']:
                    name = f'{key}-{variant}'
                    content = filled(tops, lambda field, name=name: f'zq-{name}-top-{field}-qz')
                    content.update(art='image', image=image, items=[
                        {**filled(inners, lambda field, name=name: f'zq-{name}-item-{field}-qz'), 'image': image, 'group': group}
                        for group in module.get('item_choices', {}).get('group', ['none'])])
                    preset['sections'][name] = content
                    specs.append(dict(module=key, variant=variant, content=name))
            preset['pages']['home']['sections'] = specs
            path.write_text(json.dumps(preset))
            result = subprocess.run(['hugo', '--quiet'], cwd=root, env=build.environment(), capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            # Structured data repeats fields too; only what a visitor sees counts.
            page = (root / 'public/index.html').read_text().split('<body', 1)[1]
        for key, module in registry.items():
            for level, fields, known in (('top', declared[key][0], tops), ('item', declared[key][1], inners)):
                printed = {f for f in known if any(f'zq-{key}-{v}-{level}-{f}-qz' in page for v in module['variants'])}
                with self.subTest(module=key, level=level):
                    self.assertEqual(printed, fields, 'data/modules.json and the templates disagree')


if __name__ == '__main__':
    unittest.main()
