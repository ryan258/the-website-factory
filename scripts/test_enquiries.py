#!/usr/bin/env python3
"""scripts/enquiries.py against a stand-in wrangler: no account, no network."""
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STORE = {
    'enquiry:2026-09-01T10:00:00.000Z:a': {'name': 'Older Person', 'email': 'old@example.com', 'company': '',
        'project-type': 'Landing pages', 'budget': 'Not sure yet', 'message': 'Hi', 'received': '2026-09-01T10:00:00.000Z'},
    'enquiry:2026-09-20T10:00:00.000Z:b': {'name': 'New Person', 'email': 'new@example.com', 'company': 'Acme',
        'project-type': 'Speed audits', 'budget': 'Under $2,400', 'message': '=HYPERLINK("http://x.invalid")',
        'received': '2026-09-20T10:00:00.000Z'},
}
# Stands in for `wrangler kv key list|get ... --binding ENQUIRY --remote`, including the notice
# line real wrangler can print before its answer.
FAKE = f'''import json, os, sys
store = {json.dumps(STORE)}
args = sys.argv[1:]
assert args[:2] == ['kv', 'key'] and '--remote' in args and args[args.index('--binding') + 1] == 'ENQUIRY', args
print('Resource location: remote')
if args[2] == 'list':
    prefix = args[args.index('--prefix') + 1]
    keys = sorted(store) + ['ratelimit:abc']
    print(json.dumps([{{'name': k}} for k in keys if k.startswith(prefix)]))
elif args[2] == 'get':
    print(json.dumps(store[args[3]]))
elif args[2] == 'delete':
    with open(os.environ['DELETED'], 'a') as log:
        log.write(args[3] + '\\n')
'''

class EnquiriesTests(unittest.TestCase):
    def run_script(self, *args, fake=FAKE, answer=''):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / 'wrangler.py'
            script.write_text(fake)
            deleted = Path(tmp) / 'deleted.txt'
            env = dict(os.environ, WRANGLER=f'{sys.executable} {script}', DELETED=str(deleted))
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/enquiries.py'), *args],
                                    env=env, capture_output=True, text=True, input=answer)
            result.deleted = deleted.read_text().split() if deleted.exists() else []
            return result

    def test_list_is_newest_first_and_skips_rate_limit_keys(self):
        result = self.run_script('list')
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn('New Person', lines[0])
        self.assertIn('Older Person', lines[1])

    def test_json_export_has_every_field(self):
        result = self.run_script('export', '--format', 'json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({e['email'] for e in json.loads(result.stdout)}, {'old@example.com', 'new@example.com'})

    def test_csv_export_neutralizes_formulas(self):
        result = self.run_script('export', '--format', 'csv')
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(csv.DictReader(io.StringIO(result.stdout)))
        self.assertEqual(rows[0]['name'], 'New Person')
        self.assertTrue(rows[0]['message'].startswith("'="), rows[0]['message'])

    def test_delete_removes_only_that_address_after_confirmation(self):
        result = self.run_script('delete', '--email', ' NEW@example.com ', answer='delete\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.deleted, ['enquiry:2026-09-20T10:00:00.000Z:b'])
        self.assertIn('New Person', result.stdout, 'what will be deleted is shown first')

    def test_delete_without_confirmation_deletes_nothing(self):
        for answer in ('', 'y\n', 'yes\n'):
            result = self.run_script('delete', '--email', 'new@example.com', answer=answer)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.deleted, [], answer)
            self.assertIn('Nothing was deleted', result.stdout)

    def test_delete_with_yes_and_unknown_address(self):
        self.assertEqual(self.run_script('delete', '--email', 'old@example.com', '--yes').deleted,
                         ['enquiry:2026-09-01T10:00:00.000Z:a'])
        result = self.run_script('delete', '--email', 'nobody@example.com', '--yes')
        self.assertEqual((result.returncode, result.deleted), (0, []))

    def test_summary_counts_without_personal_data(self):
        result = self.run_script('summary')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('2026-09  2', result.stdout)
        self.assertIn('1  Speed audits', result.stdout)
        for private in ('Person', '@example.com', 'HYPERLINK'):
            self.assertNotIn(private, result.stdout)

    def test_inbox_counts_from_key_names_and_flags_the_untold(self):
        result = self.run_script('inbox')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r'^2 stored enquiries\. The oldest arrived \d+ days ago')
        self.assertNotIn('Person', result.stdout)
        untold = FAKE.replace("['ratelimit:abc']", "['ratelimit:abc', 'undelivered:2026-09-20T10:00:00.000Z:b']")
        result = self.run_script('inbox', fake=untold)
        self.assertEqual(result.returncode, 1, 'an enquiry nobody was told about needs action')
        self.assertIn('1 arrived with no notice sent (from 2026-09-20)', result.stdout)

    def test_delete_removes_matching_undelivered_marker_and_ack_clears_rest(self):
        untold = FAKE.replace("['ratelimit:abc']", "['ratelimit:abc', 'undelivered:2026-09-20T10:00:00.000Z:b']")
        result = self.run_script('delete', '--email', 'new@example.com', '--yes', fake=untold)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.deleted, ['enquiry:2026-09-20T10:00:00.000Z:b', 'undelivered:2026-09-20T10:00:00.000Z:b'])
        cleared = self.run_script('ack', fake=untold)
        self.assertEqual(cleared.returncode, 0, cleared.stderr)
        self.assertEqual(cleared.deleted, ['undelivered:2026-09-20T10:00:00.000Z:b'])

    def test_an_export_file_is_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'out.csv'
            target.write_text('old')  # an existing, world-readable file is tightened too
            self.assertEqual(self.run_script('export', '--format', 'csv', '-o', str(target)).returncode, 0)
            self.assertEqual(target.stat().st_mode & 0o077, 0)
            self.assertIn('new@example.com', target.read_text())

    def triage_store(self):
        def row(stamp, name, email, message='Hello'):
            return {'name': name, 'email': email, 'company': '', 'project-type': 'Landing pages', 'budget': 'Not sure yet',
                    'message': message, 'received': f'2026-10-{stamp:02d}T10:00:00.000Z'}
        rows = [row(1, 'Ann Seller', 'Leads@Seller.invalid', 'PITCH ONE'), row(2, 'Bo Seller', 'leads@seller.invalid', 'PITCH TWO'),
                row(3, 'Cy Seller', 'leads@seller.invalid', 'PITCH THREE'),
                row(4, 'Real Client', 'client@shop.invalid', 'First note'), row(5, 'Real Client', 'client@shop.invalid', 'Second note'),
                row(6, 'Real Client', 'client@shop.invalid', 'Third note'),
                row(7, 'One Off', 'one@x.invalid', 'See <b>this</b>\nhttps://evil.invalid/x ' + 'long ' * 100)]
        return {f"enquiry:{r['received']}:{i}": r for i, r in enumerate(rows)}

    def test_triage_sets_aside_an_address_with_a_new_name_each_time_and_keeps_everyone_else(self):
        fake = FAKE.replace(json.dumps(STORE), json.dumps(self.triage_store()))
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'read.md'
            result = self.run_script('triage', '-o', str(target), fake=fake)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('7 enquiries: 3 set aside from 1 address with at least three distinct names, 4 to read.', result.stdout)
            page = target.read_text()
            self.assertEqual(target.stat().st_mode & 0o077, 0, 'personal data: owner only')
        for kept in ('First note', 'Second note', 'Third note', 'client@shop.invalid', 'one@x.invalid'):
            self.assertIn(kept, page, 'a real person who writes three times is still read')
        self.assertNotIn('PITCH', page, 'set-aside text is not repeated')
        self.assertIn('`leads@seller.invalid`: 3 messages under 3 names', page)
        self.assertLess(page.index('First note'), page.index('See <b>'), 'oldest first')
        self.assertNotIn('https://evil', page, 'a link in a message must not be clickable')
        self.assertIn('https:// evil.invalid/x', page)
        self.assertNotIn('long ' * 70, page, 'a long message is cut')

    def test_triage_reads_an_export_file_without_calling_wrangler(self):
        with tempfile.TemporaryDirectory() as tmp:
            export, target = Path(tmp) / 'enquiries.csv', Path(tmp) / 'read.md'
            with export.open('w', newline='') as handle:
                writer = csv.DictWriter(handle, fieldnames=['received', 'name', 'email', 'company', 'project-type', 'budget', 'message'])
                writer.writeheader()
                writer.writerows(self.triage_store().values())
            result = self.run_script('triage', '--from', str(export), '-o', str(target), fake='import sys; sys.exit(3)')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('7 enquiries: 3 set aside from 1 address', result.stdout)
            self.assertIn('Third note', target.read_text())

    def test_triage_uncertain_senders_empty_and_aliases(self):
        with tempfile.TemporaryDirectory() as folder:
            source, report = Path(folder)/'source.csv', Path(folder)/'read.md'
            header = 'received,name,email,message\n'
            source.write_text(header + ''.join(f'1,{name},{email},[read](../note) **hello**\n'
                                               for email in ('', 'unknown', 'x@x..org') for name in 'ABC'))
            def run(out=report):
                return self.run_script('triage', '--from', str(source), '-o', str(out), fake='import sys; sys.exit(3)')
            self.assertIn('9 to read', run().stdout)
            self.assertIn('> `[read](../note) **hello**`', report.read_text())
            link = Path(folder)/'alias.csv'
            os.link(source, link)
            for out in (source, link):
                self.assertNotEqual(run(out).returncode, 0)
            self.assertTrue(source.read_text().startswith(header))
            old = report.read_bytes()
            source.write_text('bad,columns\n')
            self.assertNotEqual(run().returncode, 0)
            self.assertEqual(old, report.read_bytes())
            source.write_text(header)
            self.assertIn('0 enquiries', run().stdout)
            self.assertNotIn('hello', report.read_text())

    def test_triage_interrupted_write_preserves_private_report(self):
        import enquiries
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder)/'existing.md'
            report.write_text('original')
            with patch.object(enquiries.os, 'replace', side_effect=OSError('interrupted')):
                with self.assertRaises(OSError):
                    enquiries.write_private(report, 'replacement')
            self.assertEqual(report.read_text(), 'original')
            self.assertEqual(list(report.parent.iterdir()), [report])

    def test_wrangler_failure_is_reported(self):
        result = self.run_script('list', fake='import sys; sys.exit(3)')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('wrangler login', result.stderr)

if __name__ == '__main__':
    unittest.main()
