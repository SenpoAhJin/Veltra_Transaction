"""Truthful, local-only command line for the Veltra sandbox prototype."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import Sequence

from . import __version__

REPO_URL = "https://github.com/SenpoAhJin/Veltra_Transaction.git"
APP_URL = "http://127.0.0.1:8000"
PRODUCTS = {
    "Payments": "Implemented sandbox intents, checkout links, capture and refunds",
    "Billing": "Not implemented",
    "Ledger": "Partial: capture and refund postings",
    "Risk": "Not implemented",
    "Graph": "Not implemented",
    "Identity": "Partial: merchant password login; synthetic verification not implemented",
    "Insights": "Partial: database driven dashboard summary",
    "Intelligence": "Partial: read-only deterministic financial assistant",
    "Reconcile": "Not implemented",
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
            return response.status == 200, f"HTTP {response.status}: {body}"
    except (OSError, ValueError, urllib.error.URLError) as exc:
        return False, str(exc)


def _python(project: Path) -> str:
    candidates = [project / ".venv312/Scripts/python.exe", project / ".venv/Scripts/python.exe", project / ".venv/bin/python"]
    return str(next((candidate for candidate in candidates if candidate.is_file()), Path(sys.executable)))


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
        report("Migrations", (project / "migrations/versions").is_dir(), "Alembic migration directory present")
        remotes = _git(project, "remote", "-v")
        report("GitHub remote", remotes.returncode == 0 and REPO_URL in remotes.stdout, remotes.stdout.splitlines()[0] if remotes.stdout else "authorized Veltra origin not configured")
    print("Note: PostgreSQL, frontend and worker services are not part of the current runnable slice.")
    return 1 if failures else 0


def _start(project: Path | None) -> int:
    if not project:
        return 2
    healthy, _ = _api_health()
    if healthy:
        print(f"Veltra is already responding at {APP_URL}")
        return 0
    python = _python(project)
    if not (project / "backend/app.py").is_file():
        print("Backend entry point is missing.", file=sys.stderr)
        return 2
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
        process = subprocess.Popen([python, "-m", "uvicorn", "backend.app:app", "--host", "127.0.0.1", "--port", "8000"], cwd=project, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=os.environ.copy(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        log.close()
    pidfile.write_text(json.dumps({"pid": process.pid, "project": str(project)}), encoding="utf-8")
    for _ in range(40):
        time.sleep(0.25)
        healthy, _ = _api_health()
        if healthy:
            print(f"Veltra API started: {APP_URL} (PID {process.pid})")
            return 0
        if process.poll() is not None:
            pidfile.unlink(missing_ok=True)
            print(f"API exited during startup. See {logfile}.", file=sys.stderr)
            return 1
    print(f"API did not become healthy. See {logfile}.", file=sys.stderr)
    return 1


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


def _stop() -> int:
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
    except (OSError, ValueError) as exc:
        pidfile.unlink(missing_ok=True)
        print(f"Unable to stop recorded process: {exc}", file=sys.stderr)
        return 1


def _menu(project: Path | None) -> int:
    if not sys.stdin.isatty():
        print("Veltra sandbox development CLI. Use `veltra --help` for commands.")
        return 0
    actions = {"1": lambda: _start(project), "2": lambda: webbrowser.open(APP_URL) or 0, "3": lambda: _status(project), "4": _stop, "5": lambda: (_stop(), _start(project))[1], "6": lambda: _logs(project), "9": lambda: _test(project), "10": lambda: _progress(project), "11": lambda: _git_status(project), "12": lambda: _doctor(project)}
    while True:
        print("\nVELTRA — Financial Infrastructure & Intelligence\nEnvironment: Development / Sandbox")
        for key, label in [("1", "Start Veltra"), ("2", "Open Dashboard"), ("3", "View System Status"), ("4", "Stop Veltra"), ("5", "Restart Veltra"), ("6", "View Logs"), ("9", "Run Tests"), ("10", "Development Progress"), ("11", "GitHub Status"), ("12", "System Diagnostics"), ("0", "Exit")]:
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


def _test(project: Path | None, args: Sequence[str] = ()) -> int:
    if not project:
        return 2
    command = [_python(project), "-m", "pytest", *args]
    return subprocess.run(command, cwd=project).returncode


def _progress(project: Path | None) -> int:
    if not project:
        return 2
    for filename in ("IMPLEMENTATION_STATUS.md", "REQUIREMENTS_TRACEABILITY.md"):
        path = project / filename
        if path.exists():
            print(f"\n--- {filename} ---")
            print(path.read_text(encoding="utf-8", errors="replace")[:5000])
    return 0


def _git_status(project: Path | None) -> int:
    if not project:
        return 2
    result = _git(project, "status", "--short", "--branch")
    print(result.stdout or result.stderr)
    print(_git(project, "remote", "-v").stdout, end="")
    return result.returncode


def _normalize(argv: Sequence[str]) -> list[str]:
    """Normalize command words only; option values and paths retain their case."""
    words = list(argv)
    known = {"help", "status", "doctor", "config", "show", "set-project", "validate", "start", "stop", "restart", "open", "dashboard", "logs", "follow", "db", "migrate", "seed", "backup", "restore", "reset", "sandbox", "scenarios", "payment", "test", "unit", "integration", "e2e", "security", "financial", "progress", "modules", "requirements", "health", "docs", "git", "log", "fetch", "push", "api", "webhooks", "worker"}
    for index, word in enumerate(words):
        if index > 0 and words[index - 1].lower() == "--project":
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
    parser.add_argument("command", nargs="*", help="status, doctor, start, stop, restart, open, logs, test, db, sandbox, progress, modules, requirements, docs, git, api, webhooks, worker, config")
    parsed = parser.parse_args(args)
    project = _project(parsed.project)
    command = parsed.command
    if not command:
        parser.print_help()
        return 0
    head = command[0]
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
        _stop()
        return _start(project)
    if head in ("open", "dashboard"):
        healthy, detail = _api_health()
        if not healthy:
            print(f"Dashboard is unavailable: {detail}", file=sys.stderr)
            return 1
        webbrowser.open(APP_URL)
        print(f"Opened {APP_URL}")
        return 0
    if head == "logs":
        if len(command) > 1 and command[1] == "follow":
            path = _config_path().parent / "runtime" / "api.log"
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
        return _logs(project)
    if head == "test":
        if len(command) > 1 and command[1] in ("unit", "integration", "e2e", "security", "financial"):
            print("This prototype does not yet split tests into categories; running the complete available suite.")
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
        if command[1] == "log" and project:
            result = _git(project, "log", "--oneline", "-10")
            print(result.stdout or result.stderr)
            return result.returncode
        if command[1] == "fetch" and project:
            result = _git(project, "fetch", "origin")
            print(result.stdout or result.stderr)
            return result.returncode
        if command[1] == "push":
            print("Push is disabled until the authorized GitHub account has write access to the configured repository.", file=sys.stderr)
            return 2
    if head == "db" and len(command) > 1 and command[1] in ("status", "migrate"):
        if not project:
            return 2
        if command[1] == "status":
            result = subprocess.run([_python(project), "-m", "alembic", "current"], cwd=project, text=True, capture_output=True)
            print(result.stdout or result.stderr)
            return result.returncode
        return subprocess.run([_python(project), "-m", "alembic", "upgrade", "head"], cwd=project).returncode
    if head == "sandbox" and len(command) > 1 and command[1] == "scenarios":
        print("tok_success, tok_declined, tok_timeout, tok_requires_action")
        return 0
    implemented = {"config", "db", "sandbox", "git"}
    if head in implemented or head in {"seed", "backup", "restore", "reset", "scenarios", "payment", "integration", "e2e", "security", "financial", "follow", "webhooks", "worker"}:
        print(f"`veltra {' '.join(command)}` is not implemented in this sandbox slice.", file=sys.stderr)
        return 2
    print(f"Unknown command: {head}. Use `veltra --help`.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
