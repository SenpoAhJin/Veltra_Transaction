"""Standalone processes call a real migrated HTTP server, not TestClient mocks."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

import pytest

pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def running_api(tmp_path_factory):
    directory = tmp_path_factory.mktemp('standalone-api')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    env = {**os.environ, 'DATABASE_URL': 'sqlite:///' + (directory / 'clients.db').as_posix(),
           'VELTRA_API_URL': base, 'VELTRA_ENV': 'sandbox'}
    subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', 'head'], cwd=ROOT,
                   env=env, check=True, capture_output=True, timeout=30)
    with (directory / 'server.log').open('w') as log:
        process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'backend.app:app',
            '--host', '127.0.0.1', '--port', str(port)], cwd=ROOT, env=env, stdout=log, stderr=log)
        try:
            for _ in range(200):
                if process.poll() is not None:
                    pytest.fail('Integration server exited; inspect ' + str(directory / 'server.log'))
                try:
                    with urlopen(base + '/health', timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.05)
            else:
                pytest.fail('Integration server did not become healthy')
            yield env
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


@pytest.mark.parametrize('language,filename', [
    ('python', 'integration.py'), ('javascript', 'integration.mjs'),
    ('typescript', 'integration.mts'), ('powershell', 'integration.ps1')])
def test_standalone_integration_client(running_api, language, filename):
    if language == 'python':
        command = [sys.executable]
    elif language in {'javascript', 'typescript'}:
        node = shutil.which('node')
        if not node:
            pytest.skip('Node 24+ required for standalone JavaScript/TypeScript clients')
        major = int(subprocess.check_output([node, '--version'], text=True).lstrip('v').split('.')[0])
        if major < 24:
            pytest.skip('Node 24+ required for typed standalone client')
        command = [node]
    else:
        powershell = shutil.which('pwsh') or shutil.which('powershell')
        if not powershell:
            pytest.skip('PowerShell required for standalone PowerShell client')
        command = [powershell, '-NoProfile', '-NonInteractive', '-File']
    result = subprocess.run([*command, str(ROOT / 'examples' / filename)], env=running_api,
                            cwd=ROOT, capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
    evidence = json.loads(result.stdout)
    assert evidence == {'client': language, 'status': 'passed', 'gross_volume': 17500, 'refunds': 2500}
