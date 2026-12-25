#!/usr/bin/env python3
"""The doctor accepts only the pinned Hugo Extended build."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import doctor  # noqa: E402

class DoctorTests(unittest.TestCase):
    def test_hugo_must_be_extended_and_pinned(self):
        self.assertTrue(doctor.hugo_ok('hugo v0.166.0+extended+withdeploy darwin/arm64 BuildDate=x', '0.166.0'))
        self.assertTrue(doctor.hugo_ok('hugo v0.166.0-78400b4de8adc99273d3e674ed6c4d14c3bdf669+extended darwin/arm64', '0.166.0'),
                        'official release binaries print the commit hash')
        self.assertFalse(doctor.hugo_ok('hugo v0.166.0 darwin/arm64', '0.166.0'), 'the standard build cannot compile the styles')
        self.assertFalse(doctor.hugo_ok('hugo v0.165.0+extended darwin/arm64', '0.166.0'))
        self.assertFalse(doctor.hugo_ok('', '0.166.0'), 'a missing hugo is not ok')

    def test_a_check_reports_a_fix_only_when_it_fails(self):
        for check in (doctor.check_python, doctor.check_git):
            status, label, fix = check()
            self.assertIn(status, ('ok', 'FIX'))
            self.assertEqual(bool(fix), status != 'ok', label)

class WranglerTests(unittest.TestCase):
    """Wrangler holds the Cloudflare login, so the copy checked against package-lock.json comes first."""
    def test_the_locked_copy_is_used_and_the_same_version_is_fetched_without_it(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(doctor, 'ROOT', Path(tmp)), mock.patch.dict(os.environ):
            os.environ.pop('WRANGLER', None)
            (Path(tmp) / '.wrangler-version').write_text('9.8.7\n')
            self.assertEqual(doctor.wrangler(), ['npx', '--yes', 'wrangler@9.8.7'])
            locked = Path(tmp) / 'node_modules/.bin/wrangler'
            locked.parent.mkdir(parents=True)
            locked.touch()
            package = Path(tmp) / 'node_modules/wrangler/package.json'
            package.parent.mkdir()
            package.write_text('{"version": "9.8.6"}')
            self.assertEqual(doctor.wrangler(), ['npx', '--yes', 'wrangler@9.8.7'], 'the pin moved and npm ci has not run since')
            package.write_text('{"version": "9.8.7"}')
            self.assertEqual(doctor.wrangler(), [str(locked)])
            os.environ['WRANGLER'] = 'python3 stand-in.py'
            self.assertEqual(doctor.wrangler(), ['python3', 'stand-in.py'], 'the tests never reach Cloudflare')

    def test_a_client_copy_carries_the_pin(self):
        import new_site
        import upgrade
        self.assertIn('.wrangler-version', new_site.FILES)
        self.assertTrue(upgrade.owned('.wrangler-version', set()))

if __name__ == '__main__':
    unittest.main()
