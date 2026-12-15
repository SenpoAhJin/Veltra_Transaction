#!/usr/bin/env python3
"""Reviewable and repeatable replacement of Veltra's standalone payment demo UI.
Does not touch FastAPI handlers, the database, the ledger or protected credentials.
"""
from __future__ import annotations
import argparse
import datetime as dt
from pathlib import Path

ASSETS = ("payment-demo.html", "payment-demo.js", "payment-demo.css")

def apply(project: Path, dry_run=False) -> list[str]:
    project = project.resolve(strict=True)
    ui = project / "backend" / "ui"
    api = project / "backend" / "app.py"
    if not ui.is_dir() or not api.is_file():
        raise RuntimeError("Not a recognized Veltra backend layout; no files changed.")
    source = api.read_text(encoding="utf-8")
    route_source = project / 'backend' / 'platform_fees.py'
    route_text = route_source.read_text(encoding='utf-8') if route_source.is_file() else ''
    has_route = 'payment-demo.html' in source or ('from backend.platform_fees import router as fees_router' in source and "@router.get('/payment-demo'" in route_text and 'payment-demo.html' in route_text)
    if not has_route or '/assets' not in source:
        raise RuntimeError("Payment demo route or assets mount not found; no files changed.")
    bundle = Path(__file__).resolve().parents[1] / 'backend' / 'ui'
    pending = []
    for name in ASSETS:
        src = (bundle / name).read_bytes()
        dest = ui / name
        if dest.is_symlink() or not dest.resolve().is_relative_to(ui.resolve()):
            raise RuntimeError(f"Unsafe target: {name}")
        if name != "payment-demo.css" and not dest.is_file():
            raise RuntimeError(f"Expected current Veltra file missing: {name}")
        old = dest.read_bytes() if dest.exists() else b""
        if old != src:
            pending.append((dest, src, old))
    if dry_run:
        for dest, new, old in pending:
            print(f"WOULD UPDATE: {dest.relative_to(project)} ({len(old)} to {len(new)} bytes)")
        if not pending: print("No Changes: The UI Patch Is Already Applied.")
        return [str(x[0].relative_to(project)) for x in pending]
    if not pending:
        print("No Changes: The UI Patch Is Already Applied.")
        return []
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = project / '.artifacts' / ('payment-demo-ui-backup-' + stamp)
    backup.mkdir(parents=True, exist_ok=False)
    for dest, _, old in pending:
        if dest.exists():
            (backup / dest.name).write_bytes(old)
    for dest, content, _ in pending:
        dest.write_bytes(content)
        print(f"UPDATED: {dest.relative_to(project)}")
    print(f"Backup Directory: {backup}")
    return [str(x[0].relative_to(project)) for x in pending]

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', type=Path, required=True)
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args()
    try: apply(args.project, args.dry_run)
    except (OSError, RuntimeError, ValueError) as e: p.error(str(e))
