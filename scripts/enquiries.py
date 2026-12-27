#!/usr/bin/env python3
"""Read contact-form enquiries stored in the live ENQUIRY KV namespace.

  python3 scripts/enquiries.py inbox                    # how many are waiting and how old (./wf inbox)
  python3 scripts/enquiries.py list                     # newest first, one line each
  python3 scripts/enquiries.py export --format csv -o enquiries.csv
  python3 scripts/enquiries.py export --format json
  python3 scripts/enquiries.py delete --email person@example.com   # a visitor's deletion request
  python3 scripts/enquiries.py summary                  # counts by month and type; no names or addresses
  python3 scripts/enquiries.py triage                   # sort them: what to read, what to set aside (./wf inbox triage)
  python3 scripts/enquiries.py triage --from enquiries.csv   # the same, from an export, without wrangler

Runs Cloudflare's wrangler against this project's wrangler.toml, so log in first with
`npx wrangler login`. Only keys starting with "enquiry:" are read; rate-limit counters are
skipped. list, export and triage only read the store. triage uses counts alone, no AI: a usable address under three or more distinct names
is flagged for review. Rows missing a usable name or address stay in the reading pile. delete shows every enquiry sent from that address and
removes them only after you type "delete" (or pass --yes); it cannot be undone. Exports
contain personal data, so keep them out of the repository and delete them when you are done.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import io
import os
import re
import tempfile
import json
from pathlib import Path
import subprocess
import sys
import doctor

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ['received', 'name', 'email', 'company', 'project-type', 'budget', 'message']

def wrangler(*args):
    result = subprocess.run([*doctor.wrangler(), 'kv', 'key', *args, '--binding', 'ENQUIRY', '--remote'],
                            cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(f'wrangler failed ({result.returncode}). Are you logged in? Try: npx wrangler login\n{result.stderr.strip()}')
    return result.stdout

def json_from(output, opener):
    """wrangler can print notices before its answer; read from the first JSON bracket."""
    start = output.find(opener)
    if start < 0:
        raise SystemExit(f'Unexpected wrangler output:\n{output.strip()[:500]}')
    return json.JSONDecoder().raw_decode(output[start:])[0]

def keyed_enquiries():
    """(KV key, enquiry) pairs, newest first."""
    keys = json_from(wrangler('list', '--prefix', 'enquiry:'), '[')
    found, failed = [], []
    for key in keys:
        try:
            found.append((key['name'], json_from(wrangler('get', key['name']), '{')))
        except (SystemExit, ValueError, KeyError) as error:
            failed.append(key.get('name', '?'))
            print(f"Could not read {key.get('name', '?')}: {error}", file=sys.stderr)
    if failed:
        raise SystemExit(f'Incomplete enquiry read: {len(failed)} of {len(keys)} records failed. No export was written; retry after resolving the read failure.')
    return sorted(found, key=lambda pair: pair[1].get('received', ''), reverse=True)

def enquiries():
    return [enquiry for _, enquiry in keyed_enquiries()]

def inbox(now=None):
    """(text, exit status) on what is waiting, from key names alone: no message is read."""
    def arrivals(prefix):  # key: <prefix><time received>:<id>
        return sorted(key['name'].removeprefix(prefix).rsplit(':', 1)[0] for key in json_from(wrangler('list', '--prefix', prefix), '['))
    stored, untold = arrivals('enquiry:'), arrivals('undelivered:')
    if not stored:
        return 'No stored enquiries.', 0
    age = ((now or datetime.now(timezone.utc)) - datetime.fromisoformat(stored[0])).days
    lines = [f'{len(stored)} stored enquiries. The oldest arrived {age} days ago'
             + (f' and is deleted in {90 - age} days.' if age < 90 else '.')]
    if untold:
        lines.append(f'{len(untold)} arrived with no notice sent (from {untold[0][:10]}). Read them with: ./wf inbox list; clear alerts with: ./wf inbox ack')
    return '\n'.join(lines), 1 if untold else 0

def ack(key_id=None):
    """Clear undelivered: markers after you have read/handled the enquiries."""
    keys = [k['name'] for k in json_from(wrangler('list', '--prefix', 'undelivered:'), '[')]
    if key_id:
        wanted = key_id if key_id.startswith('undelivered:') else f'undelivered:{key_id}'
        keys = [k for k in keys if k == wanted or k.endswith(f':{key_id}')]
    if not keys:
        print('No undelivered alerts to clear.')
        return 0
    for key in keys:
        wrangler('delete', key)
    print(f'Cleared {len(keys)} undelivered alert(s).')
    return 0

def summary(e):
    return f"{e.get('received', '?')[:16]}  {e.get('name', '')} <{e.get('email', '')}>  {e.get('project-type', '')}"

def monthly(found):
    """Counts by month and by project type, with no names or addresses, so it can go in a report."""
    months = Counter((e.get('received') or '')[:7] or 'unknown' for e in found)
    kinds = Counter(e.get('project-type') or 'not given' for e in found)
    lines = ['Enquiries by month (stored enquiries expire after 90 days, so this covers about three months):']
    lines += [f'  {month}  {count}' for month, count in sorted(months.items())] or ['  none']
    lines += ['By project type:'] + [f'  {count:>3}  {kind}' for kind, count in kinds.most_common()]
    return '\n'.join(lines)

def sender(e):
    return str(e.get('email') or '').strip().lower()

def names(group):
    return {' '.join(str(e.get('name') or '').casefold().split()) for e in group} - {''}

def triage(found):
    """Flag possible repeats. Keep uncertain identities in human review."""
    groups = defaultdict(list)
    for e in found:
        address = sender(e)
        if (re.fullmatch(r"[a-z0-9_+%-]+(?:[.][a-z0-9_+%-]+)*@[a-z0-9]+(?:-[a-z0-9]+)*(?:[.][a-z0-9]+(?:-[a-z0-9]+)*)*[.][a-z]{2,}", address)
                and str(e.get('name') or '').strip()):
            groups[address].append(e)
    aside = {address: group for address, group in groups.items() if len(names(group)) >= 3}
    read = sorted((e for e in found if sender(e) not in aside or not str(e.get('name') or '').strip()),
                  key=lambda e: str(e.get('received') or ''))
    return aside, read

def plain(value, limit=None):
    """Keep visitor text inside a single Markdown code span, including relative links."""
    text = ' '.join(str(value or '').split()).replace('`', "'").replace('://', ':// ')
    if limit and len(text) > limit:
        text = text[:limit] + '…'
    return '`' + (text or '—') + '`'

def triage_page(aside, read, source):
    total = len(read) + sum(len(group) for group in aside.values())
    times = Counter(sender(e) for e in read)
    lines = ['# Enquiries to read', '',
             f'Sorted {datetime.now().date()} from {plain(source or "the live store")}. {total} in all.', '',
             '| Pile | Count |', '|---|---|', f'| To read | {len(read)} |',
             f'| Possible repeats under at least three names | {total - len(read)} |', '',
             'Shared addresses can be legitimate. Check possible repeats before dismissing them.',
             'Messages are shortened to 300 characters. Treat all links as untrusted.', '',
             '## To read, oldest first', '']
    for number, e in enumerate(read, 1):
        address = sender(e)
        again = f' · wrote {times[address]} times' if address and times[address] > 1 else ''
        lines += [f"### {number}. {plain(str(e.get('received') or '')[:10])} · {plain(e.get('name'), 40)}", '',
                  f"- **From** {plain(address)}{again}",
                  f"- **About** {plain(e.get('project-type'), 40)} · {plain(e.get('budget'), 40)}", '',
                  f"> {plain(e.get('message'), 300)}", '']
    lines += ['## Set aside', '']
    for address, group in sorted(aside.items(), key=lambda pair: -len(pair[1])):
        dates = sorted(str(e.get('received') or '')[:10] for e in group)
        lines.append(f"- {plain(address)}: {len(group)} messages under {len(names(group))} names, {plain(dates[0])} to {plain(dates[-1])}")
    lines += ([] if aside else ['Nothing.']) + ['', 'Inspect the original CSV offline for full messages.' if source else 'Use `./wf inbox list` to inspect live messages.']
    return '\n'.join(lines) + '\n'

def write_private(target, text):
    output = Path(target)
    handle = tempfile.NamedTemporaryFile(dir=output.parent, mode='w', encoding='utf-8', delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)

def delete(email, confirm=input):
    """Delete every stored enquiry from this address after confirmation. Returns the exit status."""
    wanted = email.strip().lower()
    matches = [(key, e) for key, e in keyed_enquiries() if str(e.get('email', '')).strip().lower() == wanted]
    if not matches:
        print(f'No stored enquiries from {email.strip()}. Nothing was deleted.')
        return 0
    for _, e in matches:
        print(summary(e))
    if confirm:
        try:
            answer = confirm(f'Delete these {len(matches)} enquiries? This cannot be undone. Type "delete" to confirm: ')
        except EOFError:  # no one at the keyboard
            answer = ''
        if answer.strip().lower() != 'delete':
            print('\nCancelled. Nothing was deleted.')
            return 1
    undelivered = {k['name'] for k in json_from(wrangler('list', '--prefix', 'undelivered:'), '[')}
    for done, (key, _) in enumerate(matches):
        try:
            wrangler('delete', key)
            marker = 'undelivered:' + key.removeprefix('enquiry:')
            if marker in undelivered:
                wrangler('delete', marker)
        except SystemExit as error:
            raise SystemExit(f'Deleted {done} of {len(matches)} before a failure; run delete again for the rest.\n{error}')
    print(f'Deleted {len(matches)} enquiries from {email.strip()}. Also delete any copy in your notification '
          'service and mailbox, then tell the person it is done.')
    return 0

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('inbox', help='How many enquiries are stored, how old, and how many nobody was told about')
    sub.add_parser('list', help='Show one line per enquiry, newest first')
    export = sub.add_parser('export', help='Write every enquiry as JSON or CSV')
    export.add_argument('--format', choices=['json', 'csv'], default='json')
    export.add_argument('-o', '--output', help='File to write (default: print to the screen)')
    sub.add_parser('summary', help='Counts by month and project type, with no personal data')
    clear = sub.add_parser('ack', help='Clear undelivered-notice alerts once you have read them')
    clear.add_argument('id', nargs='?', help='Optional enquiry id or timestamp:id (default: clear all)')
    sort = sub.add_parser('triage', help='Sort the enquiries into a short file to read and a pile to set aside')
    sort.add_argument('--from', dest='source', help='Read a CSV export instead of the live store')
    sort.add_argument('-o', '--output', default='enquiries-to-read.md', help='File to write (default: enquiries-to-read.md)')
    remove = sub.add_parser('delete', help='Delete every stored enquiry sent from one email address')
    remove.add_argument('--email', required=True, help='The address the person used on the form')
    remove.add_argument('--yes', action='store_true', help='Skip the confirmation question')
    args = parser.parse_args(argv)

    if args.command == 'delete':
        return delete(args.email, confirm=None if args.yes else input)
    if args.command == 'ack':
        return ack(args.id)
    if args.command == 'inbox':
        text, status = inbox()
        print(text)
        return status
    if args.command == 'triage' and args.source:
        source, target = Path(args.source), Path(args.output)
        if source.resolve() == target.resolve() or (target.exists() and source.samefile(target)):
            raise SystemExit('Choose a different report path. The source export must be preserved.')
        try:
            with source.open(newline='', encoding='utf-8-sig') as handle:
                reader = csv.DictReader(handle, strict=True)
                fields = reader.fieldnames or []
                if not {'received', 'name', 'email', 'message'} <= set(fields) or len(fields) != len(set(fields)):
                    raise SystemExit('Expected unique CSV headings including received, name, email and message. Report unchanged.')
                found = list(reader)
                if any(None in row or None in row.values() for row in found):
                    raise SystemExit('Mismatched CSV column count. Report unchanged.')
        except (OSError, UnicodeError, csv.Error) as error:
            raise SystemExit(f'Could not read the CSV. Report unchanged. {error}') from error
    else:
        found = enquiries()
    if args.command == 'triage':
        aside, read = triage(found)
        try:
            write_private(args.output, triage_page(aside, read, args.source))
        except OSError as error:
            raise SystemExit(f'Could not replace the report. Previous report unchanged. {error}') from error
        plural = 'address' if len(aside) == 1 else 'addresses'
        print(f'{len(found)} enquiries: {len(found) - len(read)} set aside from {len(aside)} {plural} with at least three distinct names, '
              f'{len(read)} to read. Wrote {args.output}. It contains personal data; delete it when done.')
        return 0
    if args.command == 'summary':
        print(monthly(found))
        return 0
    if args.command == 'list':
        if not found:
            print('No stored enquiries.')
        for e in found:
            print(summary(e))
        print(f'{len(found)} enquiries. Stored enquiries are deleted automatically after 90 days.', file=sys.stderr)
        return 0
    if args.format == 'json':
        text = json.dumps(found, indent=2, ensure_ascii=False) + '\n'
    else:
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=FIELDS, extrasaction='ignore')
        writer.writeheader()
        # Visitors write these fields. A cell starting with = + - @ would run as a spreadsheet
        # formula, so it is prefixed with ' to open as plain text.
        safe = lambda value: "'" + value if isinstance(value, str) and value[:1] in ('=', '+', '-', '@', '\t', '\r') else value
        writer.writerows({k: safe(v) for k, v in e.items()} for e in found)
        text = buffer.getvalue()
    if args.output:
        write_private(args.output, text)
        print(f'Wrote {len(found)} enquiries to {args.output}. It contains personal data; delete it when done.', file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0

if __name__ == '__main__':
    sys.exit(main())
