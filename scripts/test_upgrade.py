#!/usr/bin/env python3
"""./wf upgrade: factory fixes reach a client copy; the client's own changes are never overwritten."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import new_site  # noqa: E402
import upgrade  # noqa: E402


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def write(root, files):
    for name, text in files.items():
        path = Path(root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.temp)
        self.factory, self.client = self.temp / 'factory', self.temp / 'client'
        write(self.factory, {'layouts/a.html': 'a1', 'layouts/b.html': 'b1', 'functions/api/x.js': 'x1',
                             'data/site.yaml': 'name: Factory', 'scripts/test_factory.py': 't1'})
        git(self.factory, 'init', '-q')
        git(self.factory, 'add', '.')
        git(self.factory, 'commit', '-qm', 'one')
        self.origin = git(self.factory, 'rev-parse', 'HEAD')
        shutil.copytree(self.factory, self.client, ignore=shutil.ignore_patterns('.git', 'test_factory.py'))
        write(self.client, {'scripts/scaffold-origin.json': json.dumps({'factory_commit': self.origin}),
                            'layouts/b.html': 'b-client', 'data/site.yaml': 'name: Client'})
        write(self.factory, {'layouts/a.html': 'a2', 'layouts/b.html': 'b2', 'layouts/c.html': 'c2',
                             'data/site.yaml': 'name: Factory 2', 'scripts/test_factory.py': 't2'})
        (self.factory / 'functions/api/x.js').unlink()
        git(self.factory, 'add', '-A')
        git(self.factory, 'commit', '-qm', 'two')
        self.head = git(self.factory, 'rev-parse', 'HEAD')

    def run_upgrade(self, write_changes):
        return upgrade.upgrade(self.client, factory=self.factory, write=write_changes)

    def test_dry_run_reports_and_changes_nothing(self):
        changes = self.run_upgrade(False)
        self.assertEqual(changes, {'update': ['layouts/a.html'], 'add': ['layouts/c.html'],
                                   'remove': ['functions/api/x.js'], 'hand-merge': ['layouts/b.html']})
        self.assertEqual((self.client / 'layouts/a.html').read_text(), 'a1')
        self.assertTrue((self.client / 'functions/api/x.js').exists())

    def test_write_applies_factory_changes_and_keeps_client_work(self):
        self.run_upgrade(True)
        self.assertEqual((self.client / 'layouts/a.html').read_text(), 'a2')
        self.assertEqual((self.client / 'layouts/c.html').read_text(), 'c2')
        self.assertFalse((self.client / 'functions/api/x.js').exists())
        self.assertEqual((self.client / 'layouts/b.html').read_text(), 'b-client', 'a client change is never overwritten')
        self.assertEqual((self.client / 'data/site.yaml').read_text(), 'name: Client', 'client data is not factory-owned')
        self.assertFalse((self.client / 'scripts/test_factory.py').exists(), 'master-only tests stay out of client copies')
        receipt = json.loads((self.client / 'scripts/scaffold-origin.json').read_text())
        self.assertEqual(receipt['factory_commit'], self.head)
        self.assertEqual(receipt['seal'], new_site.seal(self.client), 'an older copy joins the ones the MCP tools may run')
        self.assertEqual(self.run_upgrade(False)['hand-merge'], ['layouts/b.html'], 'still listed until merged by hand')
        (self.client / 'layouts/b.html').write_text('b2')
        self.assertEqual(self.run_upgrade(False), {'update': [], 'add': [], 'remove': [], 'hand-merge': []})

    def test_copy_without_recorded_commit_is_refused(self):
        (self.client / 'scripts/scaffold-origin.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, '--from'):
            self.run_upgrade(False)
        self.assertEqual(upgrade.upgrade(self.client, factory=self.factory, origin=self.origin)['update'], ['layouts/a.html'])

    def test_a_bad_commit_or_uncommitted_client_work_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'must be a commit id'):
            upgrade.upgrade(self.client, factory=self.factory, origin='--output=/tmp/x')
        git(self.client, 'init', '-q')
        with self.assertRaisesRegex(ValueError, 'uncommitted changes'):
            self.run_upgrade(True)
        self.assertEqual((self.client / 'layouts/a.html').read_text(), 'a1', 'nothing was written')
        self.assertEqual(self.run_upgrade(False)['update'], ['layouts/a.html'], 'a dry run is still allowed')
        git(self.client, 'add', '.')
        git(self.client, 'commit', '-qm', 'client work')
        self.run_upgrade(True)
        self.assertEqual((self.client / 'layouts/a.html').read_text(), 'a2')

    def test_symlinked_client_path_is_refused(self):
        (self.client / 'layouts/c.html').symlink_to(self.temp / 'outside.html')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.run_upgrade(True)
        self.assertFalse((self.temp / 'outside.html').exists())

    def test_the_seal_key_is_private_whole_and_made_once(self):
        # An interrupted or doubled first run must never leave an empty key: anyone could make that seal.
        root = self.temp / 'fresh-factory'
        key = root / 'reports/copy-seal.key'
        with patch.object(new_site, 'ROOT', root):
            with patch.object(new_site.secrets, 'token_hex', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                new_site.seal(self.client)
            self.assertFalse(key.exists(), 'stopped halfway, no key is left behind')
            first = new_site.seal(self.client)
            self.assertEqual(new_site.seal(self.client), first)
            self.assertEqual((len(key.read_text()), key.stat().st_mode & 0o777), (64, 0o600))
            self.assertEqual([p.name for p in key.parent.iterdir()], [key.name], 'no half-made file stays')
            # Another run makes the key between the look and the write: both must end up using that one.
            made = key.read_text()
            with patch.object(Path, 'is_file', return_value=False):
                self.assertEqual(new_site.seal(self.client), first)
            self.assertEqual(key.read_text(), made)

    def test_new_copy_records_the_factory_commit(self):
        client = new_site.create(self.temp / 'real-client', 'Upgrade Co', 'consultant')
        receipt = json.loads((client / 'scripts/scaffold-origin.json').read_text())
        head = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], capture_output=True, text=True)
        # A factory without Git history (npm run verify's clean copy) records no commit: --from is then required.
        self.assertEqual(receipt['factory_commit'], head.stdout.strip() if head.returncode == 0 else None)
        self.assertFalse((client / 'scripts/upgrade.py').exists(), 'upgrades run from the factory, not the copy')
        self.assertIn('factory_dirty', receipt, 'a copy made from uncommitted factory work says so')
        self.assertEqual(receipt['seal'], new_site.seal(client))
        self.assertNotEqual(receipt['seal'], new_site.seal(self.temp / 'elsewhere'), 'the seal holds for one place only')
        self.assertEqual(new_site.project_slug('a' * 53 + ' b'), 'a' * 53, 'a name cut at a hyphen does not end in one')


if __name__ == '__main__':
    unittest.main()
