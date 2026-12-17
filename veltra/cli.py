"""Truthful, local-only command line for the Veltra sandbox prototype."""

from __future__ import annotations

import argparse
from contextlib import closing
import getpass
from functools import wraps
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import Sequence
from uuid import uuid4

from . import __version__

REPO_URL = "https://github.com/SenpoAhJin/Veltra_Transaction.git"
APP_URL = "http://127.0.0.1:8000"
PRODUCTS = {
    "Payments": "Implemented sandbox intents, checkout links, capture and refunds",
    "Billing": "Sandbox catalog, invoices, subscriptions, retries and simulated clock",
    "Ledger": "Partial: capture and refund postings",
    "Risk": "Versioned deterministic rules and human review queue",
    "Graph": "Evidence-backed customer and payment relationships",
    "Identity": "Partial: merchant password login; synthetic verification not implemented",
    "Insights": "Partial: database driven dashboard summary",
    "Intelligence": "Partial: read-only deterministic financial assistant",
    "Reconcile": "Synthetic settlement imports and exception classification",
    "Connect": "Not implemented",
    "Automate": "Partial: transactional outbox; automation workflows not implemented",
    "Developers": "Partial: OpenAPI and sandbox endpoints; CLI added in this milestone",
}


def _config_path() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        return root / "Veltra" / "config.json"
    root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / "veltra" / "config.json"


def _load_config() -> dict:
    try:
        data = json.loads(_config_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_config(data: dict) -> None:
    path = _config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _project(explicit: str | None = None) -> Path | None:
    candidates = [explicit, os.environ.get("VELTRA_HOME"), _load_config().get("project")]
    current = Path.cwd().resolve()
    candidates.extend(str(p) for p in (current, *current.parents))
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate).expanduser()
        if path.is_dir() and ((path / "backend" / "app.py").is_file() or (path / "pyproject.toml").is_file()):
            return path.resolve()
    return None


def _run(args: Sequence[str], cwd: Path | None = None, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=check)


def _git(project: Path, *args: str) -> subprocess.CompletedProcess:
    return _run(["git", *args], cwd=project)


def _api_health() -> tuple[bool, str]:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"{APP_URL}/health", timeout=2) as response:
            body = json.loads(response.read().decode("utf-8"))
            expected = {"status": "ok", "mode": "simulated", "live_processing": False}
            healthy = response.status == 200 and body == expected
            if response.status == 200 and not healthy:
                return False, f"HTTP 200 from an unexpected service; expected Veltra sandbox health payload, got {body}"
            return healthy, f"HTTP {response.status}: {body}"
    except (OSError, ValueError, urllib.error.URLError) as exc:
        return False, str(exc)


def _python(project: Path) -> str:
    candidates = [project / ".venv312/Scripts/python.exe", project / ".venv/Scripts/python.exe", project / ".venv/bin/python"]
    return str(next((candidate for candidate in candidates if candidate.is_file()), Path(sys.executable)))


def _sqlite_database(project: Path) -> Path:
    if os.environ.get("VELTRA_ENV", "sandbox").lower() in {"prod", "production"}:
        raise ValueError("Destructive database operations are disabled when VELTRA_ENV is production.")
    url = os.environ.get("DATABASE_URL", "sqlite:///./veltra.db")
    prefix = "sqlite:///"
    if not url.startswith(prefix) or "?" in url or "#" in url:
        raise ValueError("This operation is restricted to a local SQLite sandbox database.")
    filename = url[len(prefix):]
    if not filename or filename == ":memory:":
        raise ValueError("A file-backed SQLite sandbox database is required.")
    path = Path(filename).expanduser()
    if not path.is_absolute():
        path = project / path
    path = path.resolve()
    try:
        path.relative_to(project.resolve())
    except ValueError as exc:
        raise ValueError("Database files must be inside the configured Veltra workspace for destructive operations.") from exc
    return path


def _validate_sqlite(path: Path, require_veltra: bool = True) -> None:
    if not path.is_file():
        raise ValueError(f"SQLite database does not exist: {path}")
    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        with closing(sqlite3.connect(uri, uri=True)) as db:
            integrity = db.execute("PRAGMA integrity_check").fetchone()
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    except sqlite3.DatabaseError as exc:
        raise ValueError("File is not a readable SQLite database.") from exc
    if not integrity or integrity[0] != "ok":
        raise ValueError("SQLite integrity check failed.")
    if require_veltra and not {"alembic_version", "merchants", "payment_intents"}.issubset(tables):
        raise ValueError("Database does not contain the required Veltra schema.")


def _replace_file(source: Path, destination: Path) -> None:
    # Windows antivirus and SQLite file scanners can briefly hold a closed database file.
    delays = (0.02, 0.05, 0.1, 0.2, 0.4, 0.8)
    for attempt, delay in enumerate((*delays, None)):
        try:
            os.replace(source, destination)
            return
        except PermissionError:
            if delay is None:
                raise
            time.sleep(delay)


def _sqlite_backup(source: Path, destination: Path, require_veltra: bool = True) -> Path:
    _validate_sqlite(source, require_veltra=require_veltra)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise ValueError(f"Backup destination already exists: {destination}")
    temp = destination.with_name(f".{destination.name}.{uuid4().hex}.tmp")
    try:
        source_uri = source.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(source_uri, uri=True)) as src, closing(sqlite3.connect(temp)) as dst:
            src.backup(dst)
            dst.commit()
            result = dst.execute("PRAGMA integrity_check").fetchone()
            if not result or result[0] != "ok":
                raise ValueError("Backup integrity verification failed.")
        _replace_file(temp, destination)
        if os.name != "nt":
            os.chmod(destination, 0o600)
        return destination
    finally:
        temp.unlink(missing_ok=True)


def _backup_dir(project: Path) -> Path:
    path = (project / "backups").resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _port_open() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", 8000), timeout=0.25):
            return True
    except OSError:
        return False


def _confirmation(command: Sequence[str], expected: str, prompt: str) -> bool:
    supplied = None
    for index, item in enumerate(command[:-1]):
        if item == "--confirm":
            supplied = command[index + 1]
            break
    if supplied == expected:
        return True
    if sys.stdin.isatty():
        try:
            return input(f"{prompt} Type {expected} to continue: ").strip() == expected
        except (EOFError, KeyboardInterrupt):
            return False
    print(f"Confirmation required: pass `--confirm {expected}`.", file=sys.stderr)
    return False


def _db_backup(project: Path, destination_arg: str | None = None) -> int:
    try:
        source = _sqlite_database(project)
        name = destination_arg or f"veltra-{time.strftime('%Y%m%d-%H%M%S')}.sqlite3"
        destination = Path(name).expanduser()
        if not destination.is_absolute():
            destination = _backup_dir(project) / destination
        destination = destination.resolve()
        destination.relative_to(project.resolve())
        _sqlite_backup(source, destination)
    except (ValueError, OSError) as exc:
        print(f"Backup failed: {exc}", file=sys.stderr)
        return 1
    print(f"Verified SQLite backup created: {destination}")
    return 0


def _db_restore(project: Path, backup_arg: str, command: Sequence[str]) -> int:
    if not _confirmation(command, "RESTORE", "This replaces the local Veltra database."):
        print("Restore cancelled.", file=sys.stderr)
        return 2
    if _port_open():
        print("Stop services using port 8000 before restoring the database.", file=sys.stderr)
        return 1
    try:
        target = _sqlite_database(project)
        backup_path = Path(backup_arg).expanduser()
        if not backup_path.is_absolute():
            backup_path = project / backup_path if backup_path.parts and backup_path.parts[0].lower() == "backups" else _backup_dir(project) / backup_path
        backup = backup_path.resolve(strict=True)
        backup.relative_to(_backup_dir(project).resolve())
        _validate_sqlite(backup)
        if backup == target:
            raise ValueError("Restore source and database target are the same file.")
        if target.exists():
            stamp = time.strftime("%Y%m%d-%H%M%S")
            _sqlite_backup(target, _backup_dir(project) / f"veltra-before-restore-{stamp}.sqlite3")
        temp = target.with_name(f".{target.name}.{uuid4().hex}.restore")
        try:
            _sqlite_backup(backup, temp)
            _replace_file(temp, target)
        finally:
            temp.unlink(missing_ok=True)
    except (ValueError, OSError) as exc:
        print(f"Restore failed: {exc}", file=sys.stderr)
        return 1
    print(f"Restored and integrity-checked Veltra database: {target}")
    return 0


def _db_reset(project: Path, command: Sequence[str]) -> int:
    if not _confirmation(command, "RESET", "This clears the local sandbox database."):
        print("Reset cancelled.", file=sys.stderr)
        return 2
    if _port_open():
        print("Stop services using port 8000 before resetting the database.", file=sys.stderr)
        return 1
    try:
        database = _sqlite_database(project)
        saved = None
        if database.exists():
            stamp = time.strftime("%Y%m%d-%H%M%S")
            saved = _sqlite_backup(database, _backup_dir(project) / f"veltra-before-reset-{stamp}.sqlite3")
            database.unlink()
            Path(str(database) + "-wal").unlink(missing_ok=True)
            Path(str(database) + "-shm").unlink(missing_ok=True)
        migration = subprocess.run([_python(project), "-m", "alembic", "upgrade", "head"], cwd=project)
        if migration.returncode:
            if saved:
                shutil.copy2(saved, database)
            return migration.returncode
    except (ValueError, OSError) as exc:
        print(f"Reset failed: {exc}", file=sys.stderr)
        return 1
    print("Local sandbox database reset and migrated. Existing data was backed up first." if saved else "Empty sandbox database created and migrated.")
    return 0


def _sandbox_seed(project: Path) -> int:
    healthy, _ = _api_health()
    if not healthy and _start(project) != 0:
        return 1
    password = os.environ.get("VELTRA_SEED_PASSWORD", "")
    if not password and sys.stdin.isatty():
        try:
            password = getpass.getpass("Password for synthetic demo merchant (12+ characters): ")
        except (EOFError, KeyboardInterrupt):
            return 2
    if len(password) < 12:
        print("Seeding requires an interactive password or VELTRA_SEED_PASSWORD (12+ characters).", file=sys.stderr)
        return 2
    email = "sandbox-merchant@example.test"

    def request(path: str, payload: dict, headers: dict | None = None) -> tuple[int, dict]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(APP_URL + path, data=data, headers={"Content-Type": "application/json", **(headers or {})}, method="POST")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(req, timeout=5) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError("Could not reach the local Veltra sandbox API.") from exc

    status, auth = request("/v1/auth/register", {"merchant_name": "Veltra Synthetic Demo", "email": email, "password": password})
    if status == 409:
        status, auth = request("/v1/auth/login", {"email": email, "password": password})
    if status != 201 and status != 200:
        print(f"Synthetic merchant registration/login failed (HTTP {status}).", file=sys.stderr)
        return 1
    bearer = {"Authorization": f"Bearer {auth['access_token']}"}
    status, customers = request("/v1/customers", {"email": "buyer@example.test", "name": "Synthetic Buyer"}, bearer)
    if status == 409:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(APP_URL + "/v1/customers", headers=bearer)
        with opener.open(req, timeout=5) as response:
            customers = json.loads(response.read().decode("utf-8"))
        customer = next((row for row in customers if row["email"] == "buyer@example.test"), None)
    elif status == 201:
        customer = customers
    else:
        print(f"Synthetic customer setup failed (HTTP {status}).", file=sys.stderr)
        return 1
    if not customer:
        print("Synthetic customer could not be resolved.", file=sys.stderr)
        return 1
    status, payment = request("/v1/payment_intents", {"amount": 50000, "currency": "PHP", "customer_id": customer["id"], "description": "Synthetic Veltra CLI seed"}, {**bearer, "Idempotency-Key": "veltra-cli-seed-v1"})
    if status not in (200, 201):
        print(f"Synthetic payment setup failed (HTTP {status}).", file=sys.stderr)
        return 1
    status, result = request(f"/v1/payment_intents/{payment['id']}/confirm", {"payment_token": "tok_success"}, bearer)
    if status != 200 or result.get("status") != "succeeded":
        print(f"Synthetic payment confirmation failed (HTTP {status}).", file=sys.stderr)
        return 1
    print(f"Synthetic demo data is ready for {email}; payment {payment['id']} is succeeded (PHP 500.00).")
    print("The configured merchant password was used but not displayed or saved.")
    return 0


def _print_project(project: Path | None) -> bool:
    if project is None:
        print("Project: NOT FOUND. Run `veltra config set-project <path>`.")
        return False
    print(f"Project: {project}")
    return True


def _status(project: Path | None) -> int:
    _print_project(project)
    healthy, detail = _api_health()
    print(f"API: {'PASS' if healthy else 'STOPPED'} ({detail})")
    if project:
        result = _git(project, "status", "--short", "--branch")
        print(f"Git: {result.stdout.strip() if result.returncode == 0 else 'UNAVAILABLE: ' + result.stderr.strip()}")
        print("Mode: sandbox; live processing disabled")
        if healthy:
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(APP_URL + '/health/runtime', timeout=2) as response:
                    runtime = json.loads(response.read())
                print('Loaded API Revision: ' + runtime['revision'] + '; Source Digest: ' + runtime['source_digest'])
                current = subprocess.run([_python(project), '-c', 'from backend.runtime import SOURCE_DIGEST; print(SOURCE_DIGEST)'], cwd=project, capture_output=True, text=True)
                if runtime['source_digest'] != current.stdout.strip(): print('API Source Is Stale; Use Veltra Restart.')
            except (OSError, ValueError, KeyError): print('Loaded API Revision: Unavailable; Restart To Enable Revision Evidence.')
        try:
            metadata = json.loads((_config_path().parent / 'runtime' / 'inbox.pid').read_text())
            running = _inbox_identity(metadata['pid'], project)
        except (OSError, ValueError, KeyError, TypeError): running = False
        print('Managed Inbox Worker: ' + ('Running; Check Tenant Heartbeat And Queue Progress.' if running else 'Stopped Or Unverified.'))
    return 0


def _doctor(project: Path | None) -> int:
    failures = 0
    def report(label: str, passed: bool, detail: str) -> None:
        nonlocal failures
        failures += not passed
        print(f"{'PASS' if passed else 'WARNING'}  {label}: {detail}")

    report("Python", sys.version_info >= (3, 11), sys.version.split()[0])
    report("Git", shutil.which("git") is not None, shutil.which("git") or "not found")
    report("Docker", shutil.which("docker") is not None, shutil.which("docker") or "not installed (optional; SQLite works locally)")
    report("Project", project is not None, str(project) if project else "configure with `veltra config set-project <path>`")
    healthy, detail = _api_health()
    report("Backend", healthy, detail)
    if project:
        report("Dependencies", Path(_python(project)).exists(), _python(project))
        observed = subprocess.run([_python(project), '-m', 'backend.diagnostics'], cwd=project, text=True, capture_output=True)
        try:
            database = json.loads(observed.stdout)
        except (ValueError, TypeError):
            database = {'reachable':False,'current':False,'error_type':'DiagnosticProcessFailed'}
        report('Database connection', bool(database.get('reachable')), database.get('dialect','unknown')+' · '+database.get('error_type','connected'))
        report('Database/migrations', bool(database.get('current')), 'applied '+str(database.get('applied_revision'))+'; expected '+str(database.get('expected_revision')))
        observations = database.get('inbox_observations', [])
        if database.get('inbox_scope_configured'):
            for observation in observations:
                report('Inbox Worker', not observation['alerts'], json.dumps(observation, default=str))
        else:
            report('Inbox Worker Scope', False, 'Configure VELTRA_INBOX_MERCHANT_IDS; ' + database.get('inbox_error_type', 'no tenant scope configured'))
        if database.get('dialect')=='postgresql':
            report('PostgreSQL runtime role',bool(database.get('restricted_runtime_role')),'must not be superuser or bypass RLS')
            report('PostgreSQL RLS',bool(database.get('rls_enforced')),str(database.get('rls_protected_tables',0))+' required tables observed')
        try:
            with urllib.request.urlopen(APP_URL+'/assets/operations.js',timeout=2) as response:
                frontend_ok=response.status==200 and b'/v1/customers' in response.read()
        except Exception:
            frontend_ok=False
        report('Frontend assets',frontend_ok,'live HTTP asset probe')
        remotes = _git(project, "remote", "-v")
        report("GitHub remote", remotes.returncode == 0 and REPO_URL in remotes.stdout, "authorized repository configured" if REPO_URL in remotes.stdout else "authorized Veltra origin not configured")
    report("CLI on PATH", shutil.which("veltra") is not None, shutil.which("veltra") or "current launcher was invoked, but veltra is not on PATH")
    print('Worker liveness is not inferred from importability or queue state. Inspect worker process output and execution/delivery history.')
    return 1 if failures else 0


def _lifecycle_locked(operation):
    @wraps(operation)
    def guarded(*args, **kwargs):
        folder = _config_path().parent / 'runtime'
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / 'lifecycle.lock').open('a+b') as lock:
            if lock.seek(0, 2) == 0: lock.write(b'0'); lock.flush()
            acquired = False
            for _ in range(80):
                lock.seek(0)
                try:
                    if os.name == 'nt':
                        import msvcrt
                        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    acquired = True
                    break
                except OSError: time.sleep(.1)
            if not acquired:
                print('Another Veltra Lifecycle Command Is Active; Retry After It Completes.', file=sys.stderr)
                return 1
            try: return operation(*args, **kwargs)
            finally:
                lock.seek(0)
                if os.name == 'nt': msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
                else: fcntl.flock(lock, fcntl.LOCK_UN)
    return guarded


@_lifecycle_locked
def _start(project: Path | None) -> int:
    if not project:
        return 2
    healthy, _ = _api_health()
    if healthy:
        print(f"Veltra is already responding at {APP_URL}")
        return _inbox_start(project)
    if _port_open():
        print("Port 8000 is occupied by a service that did not identify itself as Veltra; left it untouched.", file=sys.stderr)
        return 1
    python = _python(project)
    if not (project / "backend/app.py").is_file():
        print("Backend entry point is missing.", file=sys.stderr)
        return 2
    migration = subprocess.run([python, "-m", "alembic", "upgrade", "head"], cwd=project, text=True, capture_output=True)
    if migration.returncode:
        print("Database migration failed; API was not started.", file=sys.stderr)
        print(migration.stdout + migration.stderr, file=sys.stderr)
        return migration.returncode
    state = _config_path().parent / "runtime"
    state.mkdir(parents=True, exist_ok=True)
    pidfile, logfile = state / "api.pid", state / "api.log"
    if pidfile.exists():
        try:
            previous = json.loads(pidfile.read_text(encoding="utf-8"))
            old_pid = int(previous["pid"])
            if _managed_process(old_pid, Path(previous["project"])):
                print(f"Managed API process {old_pid} exists but is not healthy. Inspect {logfile}.", file=sys.stderr)
                return 1
            pidfile.unlink(missing_ok=True)
        except (ValueError, OSError, KeyError, TypeError, json.JSONDecodeError):
            pidfile.unlink(missing_ok=True)
    log = logfile.open("a", encoding="utf-8")
    try:
        process = subprocess.Popen([python, "-m", "uvicorn", "backend.app:app", "--app-dir", str(project), "--host", "127.0.0.1", "--port", "8000"], cwd=project, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=os.environ.copy(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        log.close()
    pidfile.write_text(json.dumps({"pid": process.pid, "project": str(project)}), encoding="utf-8")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        time.sleep(0.25)
        healthy, _ = _api_health()
        if healthy:
            print(f"Veltra API started: {APP_URL} (PID {process.pid})")
            return _inbox_start(project)
        if process.poll() is not None:
            pidfile.unlink(missing_ok=True)
            print(f"API exited during startup. See {logfile}.", file=sys.stderr)
            return 1
    print(f"API did not become healthy within 15 seconds. Managed PID {process.pid} retained; inspect `veltra logs` and `veltra doctor`, then `veltra stop` before retrying. See {logfile}.", file=sys.stderr)
    return 1


def _open_dashboard(project: Path | None) -> int:
    result = _start(project)
    if result:
        print("Veltra Could Not Connect To The Local Application. Run `veltra doctor` for diagnostics.", file=sys.stderr)
        return result
    if not webbrowser.open(APP_URL):
        print(f"Browser could not be opened automatically. Dashboard: {APP_URL}", file=sys.stderr)
        return 1
    print(f"Opened {APP_URL}")
    return 0


def _preview(project: Path | None, mode: str) -> int:
    if mode not in {"mobile", "desktop", "responsive"}:
        print("Use veltra preview mobile|desktop|responsive", file=sys.stderr)
        return 2
    if not project:
        print("Veltra project was not found.", file=sys.stderr)
        return 2
    result = _start(project)
    if result:
        return result
    print(f"Actual Veltra application: {APP_URL}")
    print("Opening Chromium with device emulation. Close the browser to finish preview.")
    result = subprocess.run([_python(project), "-m", "veltra.preview", mode, "--url", APP_URL + "/payment-demo"], cwd=project)
    if result.returncode:
        print("Install preview support: python -m pip install -r requirements-dev.txt")
        print("Then: python -m playwright install chromium")
        print(f"Fallback: open {APP_URL}; developer tools > device emulation > 390 x 844.")
    return result.returncode


def _managed_process(pid: int, project: Path) -> bool:
    if os.name == "nt":
        query = f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}' -ErrorAction SilentlyContinue; if ($p) {{ $p.CommandLine }}"
        result = subprocess.run(["powershell", "-NoProfile", "-Command", query], capture_output=True, text=True)
        command = result.stdout.lower()
        return "uvicorn" in command and "backend.app:app" in command and str(project).lower() in command
    try:
        command = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").lower()
        return "uvicorn" in command and "backend.app:app" in command and str(project).lower() in command
    except OSError:
        return False


def _inbox_identity(pid, project):
    if os.name == 'nt':
        query = f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId = {int(pid)}' -ErrorAction SilentlyContinue; if ($p) {{ $p.CommandLine }}"
        command = subprocess.run(['powershell', '-NoProfile', '-Command', query], capture_output=True, text=True).stdout
    else:
        try: command = Path(f'/proc/{int(pid)}/cmdline').read_bytes().decode(errors='replace')
        except OSError: return False
    return 'backend.inbox_worker' in command and str(project).lower() in command.lower()


def _inbox_start(project):
    state = _config_path().parent / 'runtime'
    state.mkdir(parents=True, exist_ok=True)
    pidfile = state / 'inbox.pid'
    try:
        metadata = json.loads(pidfile.read_text())
        if _inbox_identity(metadata['pid'], project):
            print('Managed Inbox Worker: Running; Use Worker Inbox Status For Processing Health.')
            return 0
    except (OSError, ValueError, KeyError, TypeError): pass
    if os.getenv('DATABASE_URL', '').startswith(('postgresql:', 'postgresql+')) and not os.getenv('VELTRA_INBOX_MERCHANT_IDS'):
        print('Inbox Worker: Not Started; Configure VELTRA_INBOX_MERCHANT_IDS For Tenant-Scoped PostgreSQL Processing.')
        return 0
    with (state / 'inbox.log').open('a', encoding='utf-8') as log:
        process = subprocess.Popen([_python(project), '-m', 'backend.inbox_worker', 'run', '--project-root', str(project)],
            cwd=project, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    pidfile.write_text(json.dumps({'pid': process.pid, 'project': str(project)}))
    time.sleep(0.3)
    if process.poll() is not None:
        pidfile.unlink(missing_ok=True)
        print('Inbox Worker Failed To Start; Inspect runtime/inbox.log.', file=sys.stderr)
        return 1
    print(f'Managed Inbox Worker Started (PID {process.pid}); Processing Health Requires Heartbeat And Queue Checks.')
    return 0


def _inbox_stop():
    pidfile = _config_path().parent / 'runtime' / 'inbox.pid'
    try:
        metadata = json.loads(pidfile.read_text())
    except (OSError, ValueError):
        pidfile.unlink(missing_ok=True)
        return 0
    try:
        if _inbox_identity(metadata['pid'], Path(metadata['project'])):
            if os.name == 'nt':
                stopped = subprocess.run(['taskkill', '/PID', str(int(metadata['pid'])), '/T', '/F'], capture_output=True)
                if stopped.returncode and _inbox_identity(metadata['pid'], Path(metadata['project'])): return 1
            else:
                os.kill(int(metadata['pid']), 15)
            print('Stopped Managed Inbox Worker; Uncommitted Leases Recover After Expiry.')
        pidfile.unlink(missing_ok=True)
        return 0
    except (OSError, KeyError, TypeError, ValueError):
        print('Unable To Verify Or Stop Managed Inbox Worker; Metadata Retained.', file=sys.stderr)
        return 1


@_lifecycle_locked
def _stop() -> int:
    inbox_result = _inbox_stop()
    if inbox_result: return inbox_result
    pidfile = _config_path().parent / "runtime" / "api.pid"
    if not pidfile.exists():
        print("No Veltra-managed API process is recorded.")
        return 0
    try:
        metadata = json.loads(pidfile.read_text(encoding="utf-8"))
        pid = int(metadata["pid"])
        project = Path(metadata["project"])
        if not _managed_process(pid, project):
            pidfile.unlink(missing_ok=True)
            print("The recorded process is no longer the Veltra API; left it untouched.")
            return 0
        if os.name == 'nt':
            stopped = subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True)
            if stopped.returncode and _managed_process(pid, project):
                print('Managed API Stop Failed; PID Metadata Retained.', file=sys.stderr)
                return 1
        else:
            os.kill(pid, 15)
        for _ in range(20):
            time.sleep(0.1)
            try:
                os.kill(pid, 0)
            except OSError:
                break
        else:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(pid), "/T"], capture_output=True)
        pidfile.unlink(missing_ok=True)
        print(f"Stopped Veltra-managed API process {pid}.")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        pidfile.unlink(missing_ok=True)
        print(f"Unable to stop recorded process: {exc}", file=sys.stderr)
        return 1


def _menu(project: Path | None) -> int:
    if not sys.stdin.isatty():
        print("Veltra sandbox development CLI. Use `veltra --help` for commands.")
        return 0
    actions = {"1": lambda: _open_dashboard(project), "2": lambda: _open_dashboard(project), "3": lambda: _status(project), "4": _stop, "5": lambda: (_stop(), _start(project))[1], "6": lambda: _logs(project), "9": lambda: _test(project), "10": lambda: _progress(project), "11": lambda: _git_status(project), "12": lambda: _doctor(project)}
    while True:
        print("\nVELTRA — Financial Infrastructure & Intelligence\nEnvironment: Development / Sandbox")
        for key, label in [("1", "Start Veltra And Open Dashboard"), ("2", "Open Dashboard"), ("3", "View System Status"), ("4", "Stop Veltra"), ("5", "Restart Veltra"), ("6", "View Logs"), ("9", "Run Tests"), ("10", "Development Progress"), ("11", "GitHub Status"), ("12", "System Diagnostics"), ("0", "Exit")]:
            print(f"{key}. {label}")
        try:
            choice = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if choice == "0":
            return 0
        action = actions.get(choice)
        if action:
            action()
        else:
            print("Unknown menu choice.")


def _logs(project: Path | None) -> int:
    path = _config_path().parent / "runtime" / "api.log"
    if not path.exists():
        print("No Veltra API log exists yet.")
        return 0
    print(path.read_text(encoding="utf-8", errors="replace")[-12000:])
    return 0


def _follow_logs(path: Path) -> int:
    if not path.exists():
        print("No Veltra API log exists yet.")
        return 0
    try:
        with path.open(encoding="utf-8", errors="replace") as log:
            log.seek(0, os.SEEK_END)
            while True:
                line = log.readline()
                if line:
                    print(line, end="", flush=True)
                else:
                    time.sleep(0.25)
    except KeyboardInterrupt:
        return 0


def _test(project: Path | None, args: Sequence[str] = ()) -> int:
    if not project:
        return 2
    command = [_python(project), "-m", "pytest", *args]
    return subprocess.run(command, cwd=project).returncode


def _progress(project: Path | None) -> int:
    if not project:
        return 2
    path = project / "REQUIREMENTS_TRACEABILITY.md"
    try:
        inventory = path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"Cannot read requirement inventory: {error}", file=sys.stderr)
        return 2
    expected = {f"VLT-{n:03d}" for n in range(1, 39)} | {f"CLI-{n:03d}" for n in range(1, 11)}
    statuses = {}
    allowed = {"NOT_STARTED", "IN_PROGRESS", "PARTIAL", "IMPLEMENTED", "TESTED", "BLOCKED", "DEFERRED"}
    for line in inventory.splitlines():
        columns = [column.strip() for column in line.strip().strip("|").split("|")]
        if columns[0] not in expected:
            continue
        identifier, status = columns[0], columns[-1]
        if identifier in statuses or status not in allowed:
            print(f"Invalid or duplicate inventory row: {identifier}", file=sys.stderr)
            return 2
        statuses[identifier] = status
    missing = expected - statuses.keys()
    if missing:
        print("Incomplete inventory; missing: " + ", ".join(sorted(missing)), file=sys.stderr)
        return 2
    original = sum(status == "TESTED" for identifier, status in statuses.items() if identifier.startswith("VLT-"))
    expanded = sum(status == "TESTED" for status in statuses.values())
    print(f"Original verified: {original}/38 ({original / 38:.1%})")
    print(f"Expanded verified: {expanded}/48 ({expanded / 48:.1%})")
    print("Only TESTED rows count; partial, blocked and skipped work does not.")
    for identifier, status in sorted(statuses.items()):
        if status != "TESTED":
            print(f"{identifier}: {status}")
    return 0


def _git_status(project: Path | None) -> int:
    if not project:
        return 2
    branch = _git(project, "branch", "--show-current")
    head = _git(project, "rev-parse", "HEAD")
    remote = _git(project, "remote", "get-url", "origin")
    if branch.returncode or head.returncode or remote.returncode:
        print("Git repository, branch, HEAD, or origin is unavailable.", file=sys.stderr)
        return 1
    name = branch.stdout.strip()
    remote_url = remote.stdout.strip()
    fetch = _git(project, "fetch", "--quiet", "origin")
    if fetch.returncode:
        print(f"Remote fetch failed: {(fetch.stderr or fetch.stdout).strip()}", file=sys.stderr)
    remote_ref = f"refs/remotes/origin/{name}"
    remote_head = _git(project, "rev-parse", "--verify", remote_ref)
    remote_hash = remote_head.stdout.strip() if remote_head.returncode == 0 else "(branch not present)"
    local_hash = head.stdout.strip()
    ahead = behind = "unknown"
    if remote_head.returncode == 0:
        counts = _git(project, "rev-list", "--left-right", "--count", f"{remote_ref}...HEAD")
        if counts.returncode == 0:
            behind, ahead = counts.stdout.split()
    elif fetch.returncode == 0:
        ahead = _git(project, "rev-list", "--count", "HEAD").stdout.strip()
        behind = "0"
    changes = _git(project, "status", "--porcelain")
    if fetch.returncode == 0:
        _record_git_sync()
    last_sync = _load_config().get("last_git_sync", "not recorded")
    print(f"Repository: {remote_url}")
    print(f"Branch: {name}")
    print(f"Local HEAD: {local_hash}")
    print(f"Remote {name}: {remote_hash}")
    print(f"Ahead/behind: {ahead}/{behind}")
    print(f"Working tree: {'clean' if not changes.stdout.strip() else 'has uncommitted changes'}")
    print(f"Last successful fetch/push recorded: {last_sync}")
    return 0 if fetch.returncode == 0 else fetch.returncode


def _record_git_sync() -> None:
    config = _load_config()
    config["last_git_sync"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        _save_config(config)
    except OSError:
        pass


def _git_doctor(project: Path | None) -> int:
    if not project:
        print("Veltra project was not found.", file=sys.stderr)
        return 2
    failures = 0

    def report(name: str, ok: bool | None, detail: str) -> None:
        nonlocal failures
        if ok is False:
            failures += 1
        label = "PASS" if ok is True else "FAIL" if ok is False else "UNKNOWN"
        print(f"{label} {name}: {detail}")

    git_path = shutil.which("git")
    report("Git", bool(git_path), git_path or "not found")
    if not git_path:
        return 1
    branch = _git(project, "branch", "--show-current")
    report("Branch", branch.returncode == 0 and bool(branch.stdout.strip()), branch.stdout.strip() or "detached or unavailable")
    remote = _git(project, "remote", "get-url", "origin")
    remote_url = remote.stdout.strip() if remote.returncode == 0 else "not configured"
    valid_remote = remote_url.rstrip("/").removesuffix(".git").lower() == REPO_URL.removesuffix(".git").lower()
    report("Authorized origin", valid_remote, remote_url)
    helper = _git(project, "config", "--get-all", "credential.helper")
    report("Credential helper", None if helper.returncode else True,
           ", ".join(line for line in helper.stdout.splitlines() if line) or "Git default/no explicit helper")
    gh = shutil.which("gh")
    report("GitHub CLI", None if not gh else True, gh or "not installed; Git credentials may still work")
    if gh:
        account = subprocess.run([gh, "api", "user", "--jq", ".login"], text=True, capture_output=True)
        report("GitHub account", account.returncode == 0,
               account.stdout.strip() if account.returncode == 0 else "not authenticated; run `gh auth login`")
        permission = subprocess.run(
            [gh, "api", "repos/SenpoAhJin/Veltra_Transaction", "--jq", ".permissions.push // false"],
            text=True, capture_output=True,
        )
        if permission.returncode == 0:
            can_push = permission.stdout.strip().lower() == "true"
            report("Repository write permission", can_push,
                   "push allowed" if can_push else "read-only; repository administrator must grant write access")
        else:
            report("Repository write permission", None, "could not verify through GitHub CLI")
    status = _git(project, "status", "--porcelain")
    report("Working tree", status.returncode == 0 and not status.stdout.strip(),
           "clean" if status.returncode == 0 and not status.stdout.strip() else "uncommitted changes")
    return 1 if failures else 0


def _git_secret_scan(project: Path) -> list[tuple[str, str]]:
    patterns = (
        ("private key", r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY"),
        ("GitHub token", r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
        ("AWS access key", r"AKIA[0-9A-Z]{16}"),
        ("credential assignment", r"(password|secret|api[_-]?key|access[_-]?token)[[:space:]]*[:=][[:space:]]*['\"][^'\"]{10,}['\"]"),
    )
    revisions = _git(project, "rev-list", "--all")
    if revisions.returncode:
        return [("Git history", "could not enumerate commits")]
    findings: set[tuple[str, str]] = set()
    for revision in revisions.stdout.splitlines():
        for label, pattern in patterns:
            result = _git(project, "grep", "-I", "-i", "-l", "-E", pattern, revision, "--")
            if result.returncode == 0:
                paths = result.stdout.splitlines()
                if label == "credential assignment":
                    # Test files deliberately carry synthetic passwords and signing secrets.
                    paths = [path for path in paths if ":tests/" not in path.replace("\\", "/")]
                findings.update((label, path) for path in paths)
    return sorted(findings)


def _git_push(project: Path | None) -> int:
    if not project:
        return 2
    remote = _git(project, "remote", "get-url", "origin")
    remote_url = remote.stdout.strip()
    if remote.returncode or remote_url.rstrip("/").removesuffix(".git").lower() != REPO_URL.removesuffix(".git").lower():
        print(f"Push blocked: origin must be the authorized repository ({REPO_URL}).", file=sys.stderr)
        return 2
    branch = _git(project, "branch", "--show-current")
    if branch.returncode or not branch.stdout.strip():
        print("Push blocked: checkout a named branch first.", file=sys.stderr)
        return 2
    branch_name = branch.stdout.strip()
    changes = _git(project, "status", "--porcelain")
    if changes.returncode or changes.stdout.strip():
        print("Push blocked: commit or discard working tree changes first.", file=sys.stderr)
        return 2
    findings = _git_secret_scan(project)
    if findings:
        print("Push blocked: potential sensitive content was found in Git history:", file=sys.stderr)
        for label, path in findings:
            print(f"  {label}: {path}", file=sys.stderr)
        return 2
    gh = shutil.which("gh")
    if gh:
        permission = subprocess.run(
            [gh, "api", "repos/SenpoAhJin/Veltra_Transaction", "--jq", ".permissions.push // false"],
            text=True, capture_output=True,
        )
        if permission.returncode == 0 and permission.stdout.strip().lower() != "true":
            print("Push not attempted: the authenticated GitHub account has read-only access. Ask a repository administrator for write access.", file=sys.stderr)
            return 1
    fetch = _git(project, "fetch", "origin")
    if fetch.returncode:
        print(fetch.stderr or fetch.stdout, file=sys.stderr, end="")
        return fetch.returncode
    remote_ref = f"refs/remotes/origin/{branch_name}"
    remote_head = _git(project, "rev-parse", "--verify", remote_ref)
    if remote_head.returncode == 0:
        counts = _git(project, "rev-list", "--left-right", "--count", f"{remote_ref}...HEAD")
        if counts.returncode or int(counts.stdout.split()[0]) > 0:
            print("Push blocked: local branch is behind origin; integrate remote commits first.", file=sys.stderr)
            return 2
        pending = _git(project, "rev-list", "--count", f"{remote_ref}..HEAD").stdout.strip()
    else:
        pending = _git(project, "rev-list", "--count", "HEAD").stdout.strip()
    if pending == "0":
        print("No commits to push; local branch is already synchronized.")
        return 0
    print(f"Pushing {pending} commit(s) to {remote_url} branch {branch_name}.")
    pushed = _git(project, "push", "--set-upstream", "origin", branch_name)
    if pushed.stdout:
        print(pushed.stdout, end="")
    if pushed.returncode:
        if pushed.stderr:
            print(pushed.stderr, file=sys.stderr, end="")
        return pushed.returncode
    verify = _git(project, "ls-remote", "origin", f"refs/heads/{branch_name}")
    local_head = _git(project, "rev-parse", "HEAD").stdout.strip()
    remote_hash = verify.stdout.split()[0] if verify.returncode == 0 and verify.stdout.split() else ""
    if verify.returncode or remote_hash != local_head:
        print("Push command succeeded but remote verification did not match local HEAD.", file=sys.stderr)
        return 1
    _record_git_sync()
    print(f"Verified remote {branch_name} at {remote_hash}.")
    return 0


def _normalize(argv: Sequence[str]) -> list[str]:
    """Normalize command words only; option values and paths retain their case."""
    words = list(argv)
    known = {"help", "status", "doctor", "config", "show", "set-project", "validate", "start", "stop", "restart", "open", "dashboard", "logs", "follow", "db", "migrate", "seed", "backup", "restore", "reset", "sandbox", "scenarios", "payment", "test", "unit", "integration", "e2e", "security", "financial", "progress", "modules", "requirements", "health", "docs", "git", "log", "fetch", "push", "doctor", "api", "webhooks", "worker"}
    known.update({"preview", "mobile", "desktop", "responsive", "inbox", "once", "run", "retry", "automate"})
    for index, word in enumerate(words):
        if index > 0 and words[index - 1].lower() in {"--confirm", "--project"}:
            continue
        if index > 1 and words[index - 2].lower() == "db" and words[index - 1].lower() in {"backup", "restore"}:
            continue
        if word.lower() == "--follow" and index > 0 and words[index - 1].lower() == "logs":
            words[index] = "follow"
            continue
        if index > 1 and words[index - 2].lower() == "config" and words[index - 1].lower() == "set-project":
            continue
        if word.startswith("-"):
            if word.lower() in {"--help", "-h", "--version"}:
                words[index] = word.lower()
            continue
        lowered = word.lower()
        if lowered in known or index == 0 and not word.startswith("-"):
            words[index] = lowered
    return words


def main(argv: Sequence[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if not raw and sys.stdin.isatty():
        return _menu(_project())
    args = _normalize(raw)
    if args and args[0] == "help":
        args[0] = "--help"
    parser = argparse.ArgumentParser(prog="veltra", description="Veltra development CLI (sandbox only)")
    parser.add_argument("--version", action="version", version=f"Veltra {__version__}")
    parser.add_argument("--project", help="Veltra workspace path")
    parser.add_argument("--confirm", help="Required exact confirmation word for destructive database operations")
    parser.add_argument("command", nargs="*", help="status, doctor, start, stop, restart, open, preview, logs, test, db, sandbox, progress, modules, requirements, docs, git, api, webhooks, worker, config")
    parsed = parser.parse_args(args)
    project = _project(parsed.project)
    command = parsed.command
    if parsed.confirm is not None:
        command.extend(("--confirm", parsed.confirm))
    if not command:
        parser.print_help()
        return 0
    head = command[0]
    if head == "preview":
        return _preview(project, command[1] if len(command) == 2 else "")
    if head == "status":
        return _status(project)
    if head == "doctor":
        return _doctor(project)
    if head == "config":
        cfg = _load_config()
        if command[1:] == ["show"]:
            print(json.dumps({"project": cfg.get("project"), "config_file": str(_config_path())}, indent=2))
            return 0
        if len(command) == 3 and command[1] == "set-project":
            path = Path(command[2]).expanduser().resolve()
            if not (path / "backend/app.py").is_file():
                print("That path does not contain a Veltra backend.", file=sys.stderr)
                return 2
            cfg["project"] = str(path)
            _save_config(cfg)
            print(f"Project registered: {path}")
            return 0
        if command[1:] == ["validate"]:
            return 0 if _print_project(project) else 1
    if head in ("start", "api"):
        return _start(project)
    if head == "stop":
        return _stop()
    if head == "restart":
        stopped = _stop()
        if stopped: return stopped
        return _start(project)
    if head in ("open", "dashboard"):
        return _open_dashboard(project)
    if head == "logs":
        if len(command) > 1 and command[1] == "follow":
            return _follow_logs(_config_path().parent / "runtime" / "api.log")
        return _logs(project)
    if head == "test":
        categories = {"unit": "unit", "integration": "integration", "e2e": "e2e", "security": "security", "financial": "financial", "mobile": "mobile"}
        if len(command) > 1:
            marker = categories.get(command[1])
            if marker:
                return _test(project, ("-m", marker))
            print(f"Unknown test category: {command[1]}", file=sys.stderr)
            return 2
        return _test(project)
    if head == "progress":
        return _progress(project)
    if head == "modules":
        for name, description in PRODUCTS.items():
            print(f"{name}: {description}")
        return 0
    if head == "requirements":
        return _progress(project)
    if head == "health":
        return _status(project)
    if head == "docs":
        if project:
            for path in sorted(project.glob("*.md")):
                print(path.name)
            return 0
        return 2
    if head == "git" and len(command) > 1:
        if command[1] == "status":
            return _git_status(project)
        if command[1] == "doctor":
            return _git_doctor(project)
        if command[1] == "log" and project:
            result = _git(project, "log", "--oneline", "-10")
            print(result.stdout or result.stderr)
            return result.returncode
        if command[1] == "fetch" and project:
            result = _git(project, "fetch", "origin")
            print(result.stdout or result.stderr)
            if result.returncode == 0:
                _record_git_sync()
            return result.returncode
        if command[1] == "push":
            return _git_push(project)
    if head == "db" and len(command) > 1:
        if not project:
            return 2
        if command[1] == "status":
            result = subprocess.run([_python(project), "-m", "alembic", "current"], cwd=project, text=True, capture_output=True)
            print(result.stdout or result.stderr)
            return result.returncode
        if command[1] == "migrate":
            return subprocess.run([_python(project), "-m", "alembic", "upgrade", "head"], cwd=project).returncode
        if command[1] == "backup":
            name = command[2] if len(command) > 2 and not command[2].startswith("--") else None
            return _db_backup(project, name)
        if command[1] == "restore" and len(command) > 2:
            return _db_restore(project, command[2], command)
        if command[1] == "reset":
            return _db_reset(project, command)
        if command[1] == "seed":
            return _sandbox_seed(project)
    if head == "sandbox" and len(command) > 1:
        if command[1] == "scenarios":
            print("tok_success, tok_declined, tok_timeout, tok_requires_action")
            return 0
        if command[1] == "status":
            return _status(project)
        if command[1] == "seed" and project:
            return _sandbox_seed(project)
        if command[1] == "reset" and project:
            return _db_reset(project, command[1:])
    if head == 'security' and project and command[1:] == ['init']:
        return subprocess.run([_python(project), '-m', 'backend.security_key'], cwd=project).returncode
    if head == "worker" and project:
        if len(command) >= 3 and command[1] == 'inbox' and command[2] in {'once', 'run', 'status', 'retry'}:
            return subprocess.run([_python(project), '-m', 'backend.inbox_worker', *command[2:]], cwd=project).returncode
        if len(command) == 4 and command[1] == 'automate' and command[2] in {'run','once'}:
            try:
                from uuid import UUID
                merchant_id = str(UUID(command[3]))
            except ValueError:
                print('Automation worker requires a merchant UUID.', file=sys.stderr)
                return 2
            worker_args = ['--merchant', merchant_id] + (['--once'] if command[2] == 'once' else [])
            return subprocess.run([_python(project), '-m', 'backend.automation_worker', *worker_args], cwd=project).returncode
        if len(command) > 1 and command[1] in {"run", "once"}:
            worker_args = ["--once"] if command[1] == "once" else []
            return subprocess.run([_python(project), "-m", "backend.webhook_worker", *worker_args], cwd=project).returncode
    implemented = {"config", "db", "sandbox", "git"}
    if head in implemented or head in {"seed", "backup", "restore", "reset", "scenarios", "payment", "integration", "e2e", "security", "financial", "follow", "webhooks", "worker"}:
        print(f"`veltra {' '.join(command)}` is not implemented in this sandbox slice.", file=sys.stderr)
        return 2
    print(f"Unknown command: {head}. Use `veltra --help`.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
