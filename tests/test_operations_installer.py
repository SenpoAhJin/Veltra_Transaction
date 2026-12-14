from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util

installer = Path(__file__).resolve().parents[1] / 'scripts' / 'apply_operations_ui.py'
spec = importlib.util.spec_from_file_location('apply_operations_ui', installer)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def test_installer_is_idempotent_and_preserves_original_navigation():
    with TemporaryDirectory() as temp:
        root = Path(temp)
        app = root / 'backend/app.py'; app.parent.mkdir(parents=True)
        app.write_text('from fastapi import FastAPI\nfrom fastapi.responses import HTMLResponse\napp = FastAPI()\nUI_DIR = Path("backend/ui")\n')
        html = root / 'backend/ui/workspace.html'; html.parent.mkdir(parents=True)
        html.write_text('<nav aria-label="Workspace"><a href="/" data-route="overview">Overview</a></nav><main></main>')
        first = mod.prepare(root, Path(__file__).resolve().parents[1])
        assert set(x.relative_to(root).as_posix() for x in first) == {'backend/app.py','backend/ui/workspace.html', 'backend/ui/operations.html','backend/ui/operations.js','backend/ui/operations.css','backend/ui/branding.js'}
        for p, value in first.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(value, encoding='utf-8')
        second = mod.prepare(root, Path(__file__).resolve().parents[1])
        assert all(p.read_text(encoding='utf-8') == value for p, value in second.items())
        assert second[app].count(mod.ROUTE_MARKER) == 1
        assert '/disputes' in second[html]
