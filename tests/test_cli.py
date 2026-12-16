import pytest
import sqlite3
import os
import subprocess
import sys
import shutil
from contextlib import closing

from veltra.cli import _db_reset, _db_restore, _follow_logs, _git_push, _normalize, _project, _sqlite_backup, _sqlite_database, main
from veltra.cli import _progress


pytestmark = pytest.mark.unit


def test_progress_counts_inventory_and_rejects_missing_requirements(tmp_path, capsys):
    from pathlib import Path
    inventory = Path('REQUIREMENTS_TRACEABILITY.md').read_text(encoding='utf-8')
    path = tmp_path / 'REQUIREMENTS_TRACEABILITY.md'
    path.write_text(inventory, encoding='utf-8')
    assert _progress(tmp_path) == 0
    output = capsys.readouterr().out
    assert 'Original verified: 35/38 (92.1%)' in output
    assert 'Expanded verified: 45/48 (93.8%)' in output
    assert 'VLT-033: PARTIAL' in output
    path.write_text('\n'.join(line for line in inventory.splitlines() if not line.startswith('| VLT-028 |')), encoding='utf-8')
    assert _progress(tmp_path) == 2
    assert 'missing: VLT-028' in capsys.readouterr().err


def test_progress_rejects_duplicate_rows(tmp_path, capsys):
    from pathlib import Path
    inventory = Path('REQUIREMENTS_TRACEABILITY.md').read_text(encoding='utf-8')
    row = next(line for line in inventory.splitlines() if line.startswith('| VLT-001 |'))
    (tmp_path / 'REQUIREMENTS_TRACEABILITY.md').write_text(inventory + '\n' + row, encoding='utf-8')
    assert _progress(tmp_path) == 2
    assert 'duplicate inventory row' in capsys.readouterr().err


def test_command_normalization_preserves_case_sensitive_paths():
    path = r"C:\Users\Demo\STATUS"
    assert _normalize(["VeLtRa", "CoNfIg", "SeT-PrOjEcT", path]) == ["veltra", "config", "set-project", path]
    assert _normalize(["--project", path, "Status"]) == ["--project", path, "status"]
    assert _normalize(["PrEvIeW", "MoBiLe"]) == ["preview", "mobile"]


def test_preview_and_mobile_test_dispatch(monkeypatch):
    import veltra.cli as cli
    calls = []
    monkeypatch.setattr(cli, '_preview', lambda project, mode: calls.append(('preview', mode)) or 0)
    monkeypatch.setattr(cli, '_test', lambda project, args: calls.append(('test', args)) or 0)
    assert main(['PREVIEW', 'MOBILE']) == 0
    assert main(['TEST', 'MOBILE']) == 0
    assert calls == [('preview', 'mobile'), ('test', ('-m', 'mobile'))]


def test_logs_follow_option_and_command_words_are_case_insensitive():
    assert _normalize(["VELTRA", "LOGS", "--FOLLOW"]) == ["veltra", "logs", "follow"]
    assert _normalize(["VeLtRa", "TeSt", "FiNaNcIaL"]) == ["veltra", "test", "financial"]
    assert _normalize(["db", "reset", "--confirm", "RESET"]) == ["db", "reset", "--confirm", "RESET"]


def test_git_push_rejects_an_unauthorized_remote_without_network_access(tmp_path, capsys):
    subprocess.run(["git", "init", "-b", "main"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "remote", "add", "origin", "https://github.com/example/other.git"],
                   cwd=tmp_path, check=True, capture_output=True)

    result = _git_push(tmp_path)

    assert result == 2
    assert "authorized repository" in capsys.readouterr().err


def test_project_discovery_uses_explicit_workspace(tmp_path, monkeypatch):
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "app.py").write_text("# synthetic fixture", encoding="utf-8")
    unrelated = tmp_path / "elsewhere"
    unrelated.mkdir()
    monkeypatch.chdir(unrelated)
    assert _project(str(tmp_path)) == tmp_path.resolve()


def _write_synthetic_db(path, merchant_name):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE alembic_version (version_num TEXT)")
        db.execute("INSERT INTO alembic_version VALUES ('0002_payment_links')")
        db.execute("CREATE TABLE merchants (id TEXT, name TEXT)")
        db.execute("INSERT INTO merchants VALUES ('synthetic-1', ?)", (merchant_name,))
        db.execute("CREATE TABLE payment_intents (id TEXT)")
        db.commit()


def test_sqlite_backup_and_confirmed_restore_validate_the_snapshot(tmp_path, monkeypatch):
    source = tmp_path / "source.sqlite3"
    target = tmp_path / "veltra.db"
    backup = tmp_path / "backups" / "known-good.sqlite3"
    _write_synthetic_db(source, "before")
    _write_synthetic_db(target, "after")
    _sqlite_backup(source, backup)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./veltra.db")
    monkeypatch.setattr("veltra.cli._port_open", lambda: False)

    result = _db_restore(tmp_path, backup.name, ["restore", backup.name, "--confirm", "RESTORE"])

    assert result == 0
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT name FROM merchants WHERE id='synthetic-1'").fetchone() == ("before",)
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def test_database_reset_refuses_without_exact_confirmation(tmp_path, monkeypatch):
    database = tmp_path / "veltra.db"
    _write_synthetic_db(database, "keep")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./veltra.db")

    assert _db_reset(tmp_path, ["reset"]) == 2
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT name FROM merchants").fetchone() == ("keep",)


def test_confirmed_database_reset_backs_up_then_recreates_migrations(tmp_path, monkeypatch):
    project = tmp_path
    shutil.copy2("alembic.ini", project / "alembic.ini")
    shutil.copytree("migrations", project / "migrations", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree("backend", project / "backend", ignore=shutil.ignore_patterns("__pycache__"))
    env = {**os.environ, "DATABASE_URL": "sqlite:///./veltra.db", "VELTRA_ENV": "sandbox"}
    migrated = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=project, env=env, capture_output=True, text=True)
    assert migrated.returncode == 0, migrated.stderr
    database = project / "veltra.db"
    with closing(sqlite3.connect(database)) as db:
        db.execute("INSERT INTO merchants (id,name,created_at) VALUES ('seed-merchant','Synthetic',CURRENT_TIMESTAMP)")
        db.commit()
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./veltra.db")
    monkeypatch.setenv("VELTRA_ENV", "sandbox")
    monkeypatch.setattr("veltra.cli._port_open", lambda: False)

    result = _db_reset(project, ["reset", "--confirm", "RESET"])

    assert result == 0
    assert list((project / "backups").glob("veltra-before-reset-*.sqlite3"))
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT COUNT(*) FROM merchants").fetchone() == (0,)
        from alembic.config import Config
        from alembic.script import ScriptDirectory
        current_head = ScriptDirectory.from_config(Config(str(project / 'alembic.ini'))).get_current_head()
        assert db.execute("SELECT version_num FROM alembic_version").fetchone() == (current_head,)


def test_destructive_database_helpers_reject_postgres_and_external_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://sandbox@localhost/veltra")
    with pytest.raises(ValueError, match="local SQLite"):
        _sqlite_database(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///../outside.db")
    with pytest.raises(ValueError, match="inside the configured Veltra workspace"):
        _sqlite_database(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./veltra.db")
    monkeypatch.setenv("VELTRA_ENV", "production")
    with pytest.raises(ValueError, match="disabled when VELTRA_ENV is production"):
        _sqlite_database(tmp_path)


def test_logs_follow_streams_new_lines_and_stops_cleanly(tmp_path, monkeypatch, capsys):
    log = tmp_path / "api.log"
    log.write_text("already written\n", encoding="utf-8")
    calls = 0

    def append_then_cancel(_delay):
        nonlocal calls
        calls += 1
        if calls == 1:
            with log.open("a", encoding="utf-8") as stream:
                stream.write("new delivery attempt\n")
        else:
            raise KeyboardInterrupt

    monkeypatch.setattr("veltra.cli.time.sleep", append_then_cancel)
    assert _follow_logs(log) == 0
    assert "new delivery attempt" in capsys.readouterr().out


def test_dashboard_open_requires_healthy_veltra_and_uses_local_url(monkeypatch, capsys):
    opened = []
    monkeypatch.setattr("veltra.cli._api_health", lambda: (True, "ok"))
    monkeypatch.setattr("veltra.cli.webbrowser.open", lambda url: opened.append(url) or True)
    assert main(["open"]) == 0
    assert opened == ["http://127.0.0.1:8000"]
    assert "Opened" in capsys.readouterr().out


def test_webhook_worker_cli_supports_once_and_foreground_modes(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("veltra.cli._project", lambda _explicit=None: tmp_path)
    monkeypatch.setattr("veltra.cli._python", lambda _project: "python-test")
    monkeypatch.setattr("veltra.cli.subprocess.run", lambda args, **kwargs: calls.append((args, kwargs)) or subprocess.CompletedProcess(args, 0))

    assert main(["worker", "once"]) == 0
    assert main(["worker", "run"]) == 0
    assert calls[0][0][-3:] == ["-m", "backend.webhook_worker", "--once"]
    assert calls[1][0][-2:] == ["-m", "backend.webhook_worker"]


def test_open_starts_before_browser_and_propagates_failure(monkeypatch):
    import veltra.cli as cli
    calls = []
    monkeypatch.setattr(cli, '_start', lambda project: calls.append('ready') or 0)
    monkeypatch.setattr(cli.webbrowser, 'open', lambda url: calls.append(url) or True)
    assert main(['open']) == 0
    assert calls == ['ready', cli.APP_URL]
    calls.clear()
    monkeypatch.setattr(cli, '_start', lambda project: 1)
    assert main(['open']) == 1
    assert calls == []


def test_open_reports_browser_failure(monkeypatch, capsys):
    import veltra.cli as cli
    monkeypatch.setattr(cli, '_start', lambda project: 0)
    monkeypatch.setattr(cli.webbrowser, 'open', lambda url: False)
    assert main(['open']) == 1
    assert cli.APP_URL in capsys.readouterr().err


def test_start_refuses_unidentified_listener(monkeypatch, tmp_path, capsys):
    import veltra.cli as cli
    monkeypatch.setattr(cli, '_api_health', lambda: (False, 'unexpected service'))
    monkeypatch.setattr(cli, '_port_open', lambda: True)
    monkeypatch.setattr(cli.subprocess, 'Popen', lambda *a, **k: pytest.fail('must not spawn'))
    assert cli._start(tmp_path) == 1
    assert 'left it untouched' in capsys.readouterr().err


def test_start_recovers_stale_pid_and_detects_child_exit(monkeypatch, tmp_path, capsys):
    import json
    import veltra.cli as cli
    (tmp_path / 'backend').mkdir()
    (tmp_path / 'backend/app.py').write_text('# fixture')
    config = tmp_path / 'config.json'
    runtime = tmp_path / 'runtime'
    runtime.mkdir()
    pidfile = runtime / 'api.pid'
    pidfile.write_text(json.dumps({'pid': 999999, 'project': str(tmp_path)}))
    monkeypatch.setattr(cli, '_config_path', lambda: config)
    monkeypatch.setattr(cli, '_api_health', lambda: (False, 'stopped'))
    monkeypatch.setattr(cli, '_port_open', lambda: False)
    monkeypatch.setattr(cli, '_managed_process', lambda *args: False)
    monkeypatch.setattr(cli.subprocess, 'run', lambda *a, **k: subprocess.CompletedProcess(a, 0, '', ''))
    class Exited:
        pid = 12345
        def poll(self):
            return 1
    monkeypatch.setattr(cli.subprocess, 'Popen', lambda *a, **k: Exited())
    monkeypatch.setattr(cli.time, 'sleep', lambda _: None)
    assert cli._start(tmp_path) == 1
    assert not pidfile.exists()
    assert 'exited during startup' in capsys.readouterr().err


def test_start_timeout_is_bounded_and_preserves_managed_pid(monkeypatch, tmp_path, capsys):
    import veltra.cli as cli
    (tmp_path / 'backend').mkdir()
    (tmp_path / 'backend/app.py').write_text('# fixture')
    monkeypatch.setattr(cli, '_config_path', lambda: tmp_path / 'config.json')
    monkeypatch.setattr(cli, '_api_health', lambda: (False, 'unavailable'))
    monkeypatch.setattr(cli, '_port_open', lambda: False)
    monkeypatch.setattr(cli.subprocess, 'run', lambda *a, **k: subprocess.CompletedProcess(a, 0, '', ''))
    class Starting:
        pid = 12345
        def poll(self):
            return None
    monkeypatch.setattr(cli.subprocess, 'Popen', lambda *a, **k: Starting())
    ticks = iter([0, 0, 16])
    monkeypatch.setattr(cli.time, 'monotonic', lambda: next(ticks))
    monkeypatch.setattr(cli.time, 'sleep', lambda _: None)
    assert cli._start(tmp_path) == 1
    assert (tmp_path / 'runtime/api.pid').exists()
    assert 'within 15 seconds' in capsys.readouterr().err
