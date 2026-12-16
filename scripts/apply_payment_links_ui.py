"""Safely integrate the Veltra Payment Links workspace into the known FastAPI layout."""
import argparse
import difflib
from pathlib import Path
import shutil
from datetime import datetime, timezone

ROUTE_MARKER = '# VELTRA_PAYMENT_LINKS_WORKSPACE_V1'
NAV_LINK = '<a href="/payment-links">Payment Links</a>'
ROUTE = '''# VELTRA_PAYMENT_LINKS_WORKSPACE_V1
@app.get("/payment-links", response_class=HTMLResponse)
def payment_links_console():
    # Same static-shell pattern as other authenticated consoles; all data
    # comes from existing merchant-scoped APIs protected by current_user.
    return HTMLResponse((UI_DIR / "payment-links.html").read_text(encoding="utf-8"))


'''
ASSETS = ('payment-links.html', 'payment-links.js', 'payment-links.css')
APP_ANCHOR = '@app.get("/payments", response_class=HTMLResponse)'
NAV_ANCHOR = '<a href="/payment-demo">Run Payment Demo</a>'

def integrate(project: Path, source: Path, dry_run: bool=False):
    project = project.resolve(); source = source.resolve()
    app = project/'backend'/'app.py'
    nav = project/'backend'/'ui'/'workspace.html'
    asset_dir = project/'backend'/'ui'
    if not app.is_file() or not nav.is_file():
        raise ValueError('Expected Veltra backend/app.py and backend/ui/workspace.html not found')
    original_app = app.read_text(encoding='utf-8')
    original_nav = nav.read_text(encoding='utf-8')
    if ('UI_DIR = Path(__file__).parent / "ui"' not in original_app or
        'app.mount("/assets", StaticFiles(directory=UI_DIR), name="assets")' not in original_app):
        raise ValueError('Unsupported backend layout; manual review required')
    if original_app.count(APP_ANCHOR) != 1: raise ValueError('Backend anchor mismatch')
    if original_nav.count(NAV_ANCHOR) != 1: raise ValueError('Navigation anchor mismatch')
    if ROUTE_MARKER in original_app:
        if original_app.count(ROUTE_MARKER)!=1 or ROUTE not in original_app:
            raise ValueError('Found conflicting payment-links route; manual merge required')
        new_app = original_app
    else:
        if '"/payment-links"' in original_app: raise ValueError('Existing /payment-links route differs; manual merge required')
        new_app = original_app.replace(APP_ANCHOR, ROUTE + APP_ANCHOR,1)
    if NAV_LINK in original_nav:
        if original_nav.count(NAV_LINK)!=1: raise ValueError('Duplicate navigation entries')
        new_nav = original_nav
    else:
        new_nav = original_nav.replace(NAV_ANCHOR, NAV_ANCHOR+'\n'+NAV_LINK,1)
    changes=[]
    for target, content in [(app,new_app),(nav,new_nav)]:
        if target.read_text(encoding='utf-8')!=content: changes.append((target,content))
    for name in ASSETS:
        orig=source.parent/'backend'/'ui'/name; dest=asset_dir/name
        if not orig.is_file():raise ValueError('Missing patch asset: '+name)
        content=orig.read_text(encoding='utf-8')
        if dest.exists() and dest.read_text(encoding='utf-8')!=content:
            raise ValueError('Existing asset differs, manual review required: '+str(dest))
        if not dest.exists(): changes.append((dest,content))
    if dry_run:
        print('DRY RUN: '+str(len(changes))+' change(s)')
        for path,content in changes:
            print('PROPOSED: '+str(path.relative_to(project)))
            if path in (app,nav):
                before=path.read_text(encoding='utf-8').splitlines()
                after=content.splitlines()
                print('\n'.join(list(difflib.unified_diff(before, after, fromfile='before',tofile='after',lineterm=''))[:22]))
        return len(changes)
    if not changes:
        print('No Changes. Patch Is Already Installed.')
        return 0
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup_dir=project/'.artifacts'/('payment-links-backup-'+stamp)
    backup_dir.mkdir(parents=True,exist_ok=False)
    for target,_ in changes:
        if target.exists():
            saved=backup_dir/target.relative_to(project);saved.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,saved)
    written=[]
    try:
        for target,content in changes:
            target.parent.mkdir(parents=True,exist_ok=True);target.write_text(content,encoding='utf-8');written.append(target)
    except Exception:
        for target in reversed(written):
            backup=backup_dir/target.relative_to(project)
            if backup.exists():shutil.copy2(backup,target)
            elif target.exists():target.unlink()
        raise
    print(f'Installed {len(changes)} File(s); Backup: {backup_dir}')
    return len(changes)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description='Veltra Payment Links Additive Installer')
    cli.add_argument('--project',type=Path,required=True)
    cli.add_argument('--dry-run',action='store_true')
    a=cli.parse_args()
    integrate(a.project,Path(__file__).resolve().parent,a.dry_run)
