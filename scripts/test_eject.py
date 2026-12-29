#!/usr/bin/env python3
"""Eject: a plain Hugo copy with no factory attached, proven to build the same site. Local only."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


new_site, build = load('new_site'), load('build')
GONE = ('scripts', 'schemas', 'wf', '.mcp.json', 'AGENTS.md', 'factory-capabilities.json', 'package.json',
        'data/modules.json', 'data/examples.json', 'data/tones.json', 'data/content-review.json', 'layouts/_default/catalog.html',
        'layouts/_default/kit.html', 'assets/js/workflow')


class EjectTests(unittest.TestCase):
    def eject(self, client, destination, *flags):
        return subprocess.run([sys.executable, str(client / 'scripts/eject.py'), str(destination), *flags],
                              env=build.environment(), capture_output=True, text=True)

    def test_a_copy_ejected_without_the_spam_check_says_which_lines_to_add(self):
        import eject
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary)
            (out / 'contact').mkdir()
            (out / 'contact/index.html').write_text('<form class=contact-form name=project-enquiry></form>')
            (out / 'index.html').write_text('<h1>Home</h1>')
            (out / '_headers').write_text("/*\n  Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'\n")
            note = eject.turnstile_note(out)
            self.assertIn("/contact/\n  ! Content-Security-Policy\n  Content-Security-Policy: default-src 'self'; "
                          "script-src 'self' https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; style-src 'self'\n", note)
            self.assertNotIn('\n/\n', note, 'only pages that show the form need the rule')

    def test_client_copy_ejects_to_plain_hugo(self):
        preset = new_site.available_presets()[0]
        with tempfile.TemporaryDirectory() as temporary:
            client = new_site.create(Path(temporary) / 'client', 'Eject Co', preset)
            self.assertEqual(preset, '258webco', 'this test is meant to cover the branded preset')
            self.assertNotRegex((client / 'data/site.yaml').read_text(), r'(?m)^brand:', 'a copy never inherits the 258 brand')
            # Plain Hugo cannot add the spam check's CSP rule, so the copy must carry the finished _headers.
            hugo = client / 'hugo.toml'
            hugo.write_text(hugo.read_text().replace("turnstileSiteKey = ''", "turnstileSiteKey = '1x00000000000000000000AA'"))
            built = subprocess.run([sys.executable, str(client / 'scripts/build.py')], cwd=client, env=build.environment(),
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            home = (client / 'public/index.html').read_text()
            self.assertNotIn('/js/edition', home)
            self.assertNotIn('edition-toggle', home)
            self.assertFalse([f.name for f in (client / 'public/css').glob('*') if '258webco' in f.name])
            (client / 'data/content-review.json').write_text('{"reviewer": "Someone"}')
            refused = self.eject(client, Path(temporary) / 'out')
            self.assertNotEqual(refused.returncode, 0, 'a new copy still has sample text')
            self.assertIn('To be confirmed', refused.stderr + refused.stdout)
            self.assertFalse((Path(temporary) / 'out').exists())
            result = self.eject(client, Path(temporary) / 'out', '--draft')
            self.assertEqual(result.returncode, 0, result.stderr)
            out = Path(temporary) / 'out'
            for name in GONE:
                self.assertFalse((out / name).exists(), name)
            self.assertNotIn('hugo.Data.modules', (out / 'layouts/partials/factory/module.html').read_text())
            self.assertEqual([p.name for p in (out / 'data/presets').iterdir()], [f'{preset}.json'])
            self.assertIn('hugo --minify', (out / 'README.md').read_text())
            self.assertNotIn('scripts/', (out / 'docs/cloudflare-setup.md').read_text())
            self.assertIn('frame-src https://challenges.cloudflare.com', (out / 'static/_headers').read_text())
            self.assertIn('already carries the security rule', (out / 'docs/cloudflare-setup.md').read_text())
            self.assertFalse((out / 'resources').exists())
            again = self.eject(client, out, '--draft')
            self.assertNotEqual(again.returncode, 0, 'an existing destination must be refused')
            inside = self.eject(client, client / 'delivery', '--draft')
            self.assertNotEqual(inside.returncode, 0, 'a destination inside the source must be refused')


if __name__ == '__main__':
    unittest.main()
