#!/usr/bin/env python3
"""Safe, idempotent installer for Veltra's existing FastAPI HTML/JS workspace.

Usage (from the Veltra repository root):
  python path/to/apply_operations_ui.py --project .
  python path/to/apply_operations_ui.py --project . --dry-run

No database changes, financial service changes, or live-processing changes.
"""
from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path
import shutil
import sys

ASSETS = ("operations.html", "operations.css", "operations.js", "branding.js")
SECTIONS = ("customers", "disputes", "reconcile", "risk", "insights", "developers")
ROUTE_MARKER = "# Veltra operations UI routes (existing merchant-scoped sandbox APIs)"
ROUTES = '''\n\n# Veltra operations UI routes (existing merchant-scoped sandbox APIs)
# The page itself contains no data; every API call requires a bearer session.
def operations_console():
    return HTMLResponse((UI_DIR / "operations.html").read_text(encoding="utf-8"))


for _operations_section in ("customers", "disputes", "reconcile", "risk", "insights", "developers"):
    app.add_api_route(
        f"/{_operations_section}", operations_console,
        methods=["GET"], response_class=HTMLResponse,
        include_in_schema=False,
    )
'''
NAV_START = '<nav aria-label="Workspace">'
NAV_END = '</nav>'
NAV = '''<nav aria-label="Workspace">
<a href="/" data-route="overview">Overview</a><a href="/payments" data-route="payments">Payments</a>
<a href="/customers">Customers</a><a href="/billing">Billing</a><a href="/disputes">Disputes</a>
<a href="/reconcile">Reconcile</a><a href="/risk">Risk &amp; Graph</a><a href="/insights">Insights</a>
<a href="/identity">Identity</a><p class="nav-label">Workspace Controls</p>
<a href="/connect">Connect</a>
<a href="/automate">Automate</a>
<a href="/developers">Developers</a>
<a href="/administration">Administration · role restricted</a>
<a href="/privacy">Privacy</a>
<a href="/security">Security Settings</a>
</nav>'''


def prepare(root: Path, pack: Path):
    app = root / 'backend/app.py'
    html = root / 'backend/ui/workspace.html'
    if not app.is_file() or not html.is_file():
        raise ValueError('Not an existing Veltra project: backend/app.py or workspace.html is missing')
    code = app.read_text(encoding='utf-8')
    current = html.read_text(encoding='utf-8')
    if 'app = FastAPI(' not in code or 'UI_DIR' not in code or 'HTMLResponse' not in code:
        raise ValueError('Unexpected FastAPI source; refusing to modify routes')
    if NAV_START not in current or NAV_END not in current:
        raise ValueError('Unexpected workspace sidebar; refusing to rewrite navigation')
    if 'data-route="overview"' not in current:
        raise ValueError('Expected existing Overview route not found')
    if ROUTE_MARKER not in code:
        # refuse to shadow someone else's implementations
        for section in SECTIONS:
            if f'@app.get("/{section}"' in code or f'@app.get(\'/{section}\'' in code:
                raise ValueError(f'Existing /{section} route found; integrate manually')
        code += ROUTES
    left = current.index(NAV_START)
    right = current.index(NAV_END, left) + len(NAV_END)
    current = current[:left] + NAV + current[right:]
    result = {app: code, html: current}
    for filename in ASSETS:
        src = pack / 'backend/ui' / filename
        if not src.is_file():
            raise ValueError(f'Missing patch asset: {src}')
        result[root / 'backend/ui' / filename] = src.read_text(encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, default=Path('.'))
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    root = args.project.expanduser().resolve()
    pack = Path(__file__).resolve().parent.parent
    try:
        changes = prepare(root, pack)
        changed = {p: content for p, content in changes.items() if not p.exists() or p.read_text(encoding='utf-8') != content}
        if not changed:
            print('No changes: already installed.')
            return 0
        print('Files to change:', *(str(x.relative_to(root)) for x in changed), sep='\n  ')
        if args.dry_run:
            print('DRY RUN: no files modified.')
            return 0
        backup_dir = root / '.artifacts' / ('operations-ui-backup-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
        for dst in changed:
            if dst.exists():
                target = backup_dir / dst.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, target)
        for dst, content in changed.items():
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(content, encoding='utf-8')
        print('Operations UI installed. Original changed files backed up to', backup_dir)
        print('Next: run the Veltra automated test suite and browser acceptance tests.')
        return 0
    except (OSError, ValueError) as err:
        print('Installer stopped safely:', err, file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
