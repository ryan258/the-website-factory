#!/usr/bin/env python3
"""Check that this machine can build and test the factory; print one fix for each problem.

  python3 scripts/doctor.py      # exit 1 only when a required tool is missing or the wrong version

"ok" is good, "warn" limits something optional (browser checks, AI drafting, lint), "FIX" blocks the build.
"""
import importlib.metadata
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def run(*command):
    try:
        done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ''
    return (done.stdout + done.stderr).strip()

def pin(name):
    path = ROOT / name
    return path.read_text().strip() if path.is_file() else ''

def wrangler():
    """The command for Cloudflare's tool: the copy npm ci checked against package-lock.json, else the same version
    fetched on the spot. WRANGLER replaces both (the tests use a stand-in)."""
    if os.environ.get('WRANGLER'):
        return shlex.split(os.environ['WRANGLER'])
    locked, installed = ROOT / 'node_modules/.bin/wrangler', ROOT / 'node_modules/wrangler/package.json'
    # An installed copy counts only at the pinned version: after the pin moves, it is stale until npm ci runs again.
    current = locked.is_file() and installed.is_file() and json.loads(installed.read_text()).get('version') == pin('.wrangler-version')
    return [str(locked)] if current else ['npx', '--yes', f"wrangler@{pin('.wrangler-version')}"]

def hugo_ok(text, want):
    """True for the Extended build at the pinned version. Homebrew prints "hugo v0.166.0+extended+withdeploy";
    official release binaries add the commit: "hugo v0.166.0-78400b4de8ad+extended"."""
    found = re.search(r'v(\d+\.\d+\.\d+)(?:-[0-9a-f]+)?\+extended', text)
    return bool(found) and found.group(1) == want

def check_python():
    ok = sys.version_info >= (3, 11)
    return ('ok' if ok else 'FIX', f'Python {platform.python_version()}', '' if ok else 'install Python 3.11 or newer')

def check_git():
    return ('ok', 'git', '') if shutil.which('git') else ('FIX', 'git', 'install git (the handover report and clean-tree check use it)')

def check_hugo():
    want = pin('.hugo-version')
    private = ROOT / '.tools/hugo/hugo'
    found = str(private) if private.is_file() else 'hugo'
    if hugo_ok(run(found, 'version'), want):
        return 'ok', f'Hugo Extended {want}', ''
    return 'FIX', f'Hugo Extended {want}', 'run: python3 scripts/setup.py (installs the pinned Hugo privately in .tools/hugo)'

def check_sass():
    want = pin('.sass-version')
    private = ROOT / '.tools/dart-sass/sass'
    found = str(private) if private.is_file() else shutil.which('sass')
    if found and run(found, '--version').split()[:1] == [want]:
        return 'ok', f'Dart Sass {want}', ''
    return 'FIX', f'Dart Sass {want}', 'run: python3 scripts/setup.py'

def check_node():
    version = run('node', '--version').lstrip('v')
    if version and int(version.split('.')[0]) >= 22:
        return 'ok', f'Node {version}', ''
    return 'warn', 'Node 22 (browser checks, contact tests)', 'install Node 22, the version CI uses'

def check_browser():
    if not (ROOT / 'node_modules').is_dir():
        return 'warn', 'Playwright browser', 'run: npm ci && npx playwright install chromium'
    executable = run('node', '-e', "console.log(require('playwright').chromium.executablePath())")
    if executable and Path(executable).exists():
        return 'ok', 'Playwright browser', ''
    return 'warn', 'Playwright browser', 'run: npx playwright install chromium'

def pip_fix():
    """How to install requirements-dev.txt here. Homebrew's Python refuses pip installs (PEP 668),
    and a Python upgrade leaves earlier installs behind, so a project .venv is the durable fix there."""
    managed = (Path(sysconfig.get_path('stdlib')) / 'EXTERNALLY-MANAGED').is_file() and sys.prefix == sys.base_prefix
    if managed:
        return ('this Python refuses pip installs. Run: python3 -m venv .venv && .venv/bin/pip install '
                '-r requirements-dev.txt, then source .venv/bin/activate before running checks')
    return 'run: pip install -r requirements-dev.txt'

def check_anthropic():
    want = (re.search(r'anthropic==([\d.]+)', pin('requirements-dev.txt')) or [None, ''])[1]
    try:
        have = importlib.metadata.version('anthropic')
    except importlib.metadata.PackageNotFoundError:
        return 'warn', 'anthropic SDK (AI drafting and npm test)', pip_fix()
    if have != want:
        return 'warn', f'anthropic {have}', f'requirements-dev.txt pins {want}; older SDKs fail on `fallbacks`. {pip_fix()}'
    return 'ok', f'anthropic {have}', ''

def check_ruff():
    if shutil.which('ruff') or run(sys.executable, '-m', 'ruff', '--version').startswith('ruff'):
        return 'ok', 'ruff (lint)', ''
    return 'warn', 'ruff (npm run lint)', pip_fix()

def main():
    problems = 0
    for check in (check_python, check_git, check_hugo, check_sass, check_node, check_browser, check_anthropic, check_ruff):
        status, label, fix = check()
        print(f'{status:<5} {label}' + (f' -- {fix}' if fix else ''))
        problems += status == 'FIX'
    vertical = ROOT / 'scripts/vertical_site.py'
    if vertical.is_file():
        import importlib.util
        if importlib.util.find_spec('yaml') is None:
            print('warn  Contractor vertical: install its optional dependency with python3 -m pip install -r requirements-vertical.txt')
    print('Ready to build.' if not problems else f'{problems} problem(s) block the build; fix them first.')
    return 1 if problems else 0

if __name__ == '__main__':
    sys.exit(main())
