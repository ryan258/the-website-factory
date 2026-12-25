#!/usr/bin/env python3
"""Bring committed factory fixes into a client copy without touching the client's own work.

Run from the factory: ./wf upgrade ../client (a dry run), then add --write. Each factory-owned
file is compared in three versions: the factory commit the copy came from, the factory's
current commit, and the client's file. A file the client never changed takes the new version.
A file the client changed is left alone and listed for a hand merge. Uncommitted factory
changes are never sent. Nothing is built, committed, or deployed.
"""
import argparse
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = 'scripts/scaffold-origin.json'
# Code and contracts the factory owns. Content, presets, business details, images, fonts,
# hugo.toml, package.json, wrangler.toml and docs belong to the client and are never touched.
OWNED = ('layouts/', 'functions/', 'schemas/', 'assets/js/', 'assets/scss/', 'scripts/', 'static/_headers',
         'static/_routes.json', 'data/modules.json', 'data/strings.json', 'data/tones.json', 'data/palettes.json', 'data/fonts.json',
         '.hugo-version', '.sass-version', '.wrangler-version', 'wf', 'requirements-dev.txt', 'ruff.toml')
NAMES = ('update', 'add', 'remove', 'hand-merge')


def factory_only():
    from new_site import MASTER_ONLY_TESTS
    return {f'scripts/{name}' for name in MASTER_ONLY_TESTS} | {'scripts/vertical_site.py', 'scripts/upgrade.py', 'scripts/stage.py', 'scripts/package.py', RECEIPT}


def owned(path, skip):
    if path in skip or path.startswith('scripts/fixtures/') or '..' in Path(path).parts:
        return False
    return any(path == entry or (entry.endswith('/') and path.startswith(entry)) for entry in OWNED)


def git(factory, *args):
    result = subprocess.run(['git', '-C', str(factory), *args], capture_output=True)
    if result.returncode:
        raise ValueError(f'git {args[0]} failed in {factory}: {result.stderr.decode().strip()}')
    return result.stdout


def snapshot(factory, commit, skip):
    """{path: (bytes, mode)} for every factory-owned file at one commit."""
    with tarfile.open(fileobj=io.BytesIO(git(factory, 'archive', commit))) as archive:
        return {m.name: (archive.extractfile(m).read(), m.mode) for m in archive.getmembers()
                if m.isfile() and owned(m.name, skip)}


def plan(base, new, client, pending=()):
    """pending: files an earlier upgrade left for a hand merge; listed until they match the factory."""
    changes = {name: [] for name in NAMES}
    for path in sorted(set(base) | set(new) | (set(pending) & set(new))):
        target = client / path
        mine = target.read_bytes() if target.is_file() else None
        was, now = base.get(path, (None,))[0], new.get(path, (None,))[0]
        if mine == now or (was == now and path not in pending):
            continue  # already current, or the factory did not change it
        if mine != was:
            changes['hand-merge'].append(path)  # the client changed or removed it
        elif now is None:
            changes['remove'].append(path)
        else:
            changes['add' if mine is None else 'update'].append(path)
    return changes


def origin_of(client, origin=None):
    """The client folder, its receipt, and the factory commit it was made from."""
    client = Path(client).expanduser().resolve()
    receipt_path = client / RECEIPT
    if not receipt_path.is_file():
        raise ValueError(f'{client} is not a factory client copy (no {RECEIPT}).')
    receipt = json.loads(receipt_path.read_text())
    origin = origin or receipt.get('factory_commit')
    if not origin:
        raise ValueError('This copy does not record the factory commit it was made from. '
                         'Pass --from COMMIT (git log in the factory, around the day the copy was made).')
    # The value goes to git as an argument, and it comes from a file in the client folder.
    if not re.fullmatch(r'[0-9a-f]{7,40}', str(origin)):
        raise ValueError(f'The factory commit must be a commit id (7 to 40 hex characters), not {origin!r}.')
    return client, receipt, origin


def uncommitted(folder):
    """True when `folder` is its own Git repository and has changes that are not committed."""
    top = subprocess.run(['git', '-C', str(folder), 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    if top.returncode or Path(top.stdout.strip()).resolve() != Path(folder).resolve():
        return False  # not a repository of its own, so there is nothing to compare against
    return bool(git(folder, 'status', '--porcelain').strip())


def upgrade(client, factory=ROOT, origin=None, write=False):
    from new_site import seal
    client, receipt, origin = origin_of(client, origin)
    receipt_path = client / RECEIPT
    head = git(factory, 'rev-parse', 'HEAD').decode().strip()
    skip = factory_only()
    new = snapshot(factory, head, skip)
    changes = plan(snapshot(factory, origin, skip), new, client, receipt.get('hand_merge', []))
    if write:
        # An upgrade is undone with Git. On top of uncommitted work it could not be told apart from it.
        if uncommitted(client):
            raise ValueError('The client copy has uncommitted changes. Commit them first, so the upgrade can be reviewed and undone on its own.')
        for path in changes['update'] + changes['add'] + changes['remove']:
            target = client / path
            if any(p.is_symlink() for p in [target, *target.parents] if p == client or client in p.parents):
                raise ValueError(f'Refusing to write through a symlink: {path}')
        for path in changes['update'] + changes['add']:
            target = client / path
            target.parent.mkdir(parents=True, exist_ok=True)
            data, mode = new[path]
            target.write_bytes(data)
            target.chmod(mode & 0o777)
        for path in changes['remove']:
            (client / path).unlink()
        receipt['factory_commit'] = head
        receipt['hand_merge'] = changes['hand-merge']
        receipt['seal'] = seal(client)
        receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    return changes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('client', help='the client copy folder')
    parser.add_argument('--write', action='store_true', help='apply the changes (default: show them only)')
    parser.add_argument('--from', dest='origin', metavar='COMMIT', help='factory commit the copy came from, if it does not record one')
    args = parser.parse_args(argv)
    try:
        client, receipt, origin = origin_of(args.client, args.origin)
        head = git(ROOT, 'rev-parse', 'HEAD').decode().strip()
        changes = upgrade(client, origin=origin, write=args.write)
    except (OSError, ValueError) as error:
        print(f'Not upgraded: {error}', file=sys.stderr)
        return 1
    print(f'Factory {origin[:7]} -> {head[:7]} for {client}')
    if receipt.get('factory_dirty'):
        print('Note: this copy was made while the factory had uncommitted changes, so some files may be listed '
              'for a hand merge that the client never touched.')
    if git(ROOT, 'status', '--porcelain').strip():
        print('Note: uncommitted factory changes are not included. Only committed work is sent.')
    labels = {'update': 'Update', 'add': 'Add', 'remove': 'Remove', 'hand-merge': 'Hand-merge (the client changed these; left alone)'}
    for name in NAMES:
        if changes[name]:
            print(f'\n{labels[name]}: {len(changes[name])}\n' + '\n'.join(f'  - {path}' for path in changes[name]))
    if changes['hand-merge']:
        print(f'\nSee what the factory changed: git -C {ROOT} diff {origin[:7]} {head[:7]} -- ' + ' '.join(changes['hand-merge']))
    print('\nNot compared: package.json, .gitignore and .github/workflows/ are written for each copy. Check those by hand.')
    if not any(changes.values()):
        print('Nothing to do: the copy has every committed factory change.')
    elif args.write:
        print('\nWritten. Next, in the client copy: ./wf check, review the diff, then deploy as usual.')
    else:
        print('\nDry run: nothing changed. Commit the client copy first, then run again with --write.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
