"""Revision sampled once at import; moving Git HEAD cannot relabel a running process."""
import hashlib
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
if os.getenv('VELTRA_ENV', 'sandbox').lower() not in {'development', 'sandbox', 'synthetic_sandbox', 'staging'}:
    raise RuntimeError('Only synthetic development, sandbox and staging environments are supported')
if os.getenv('VELTRA_LIVE_PROCESSING', 'false').lower() not in {'false', '0', 'off', ''}:
    raise RuntimeError('Live payment activation is unavailable')


def source_digest():
    digest = hashlib.sha256()
    for path in sorted((ROOT / 'backend').rglob('*.py')):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


try:
    REVISION = os.getenv('VELTRA_BUILD_REVISION') or subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
        capture_output=True, text=True, timeout=3).stdout.strip() or 'unknown'
except (OSError, subprocess.TimeoutExpired):
    REVISION = 'unknown'
SOURCE_DIGEST = source_digest()
PID = os.getpid()


def runtime_report():
    return {'revision': REVISION, 'source_digest': SOURCE_DIGEST, 'pid': PID,
            'mode': 'simulated', 'live_processing': False}
