"""Foreground local supervisor; installs no machine service and never migrates data."""
import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time

from backend.service_runtime import instance_lock, merchant_scope, state_directory


def stop_child(child, timeout=25):
    if child.poll() is not None:
        return
    try:
        if os.name == 'nt':
            child.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            child.terminate()
    except OSError:
        child.kill()
    try:
        child.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait(timeout=5)


def supervise(commands, stopped, *, restart_seconds=2, shutdown_seconds=25):
    """Restart only owned direct children, retaining OS instance locks in workers."""
    children, failures, next_start = {}, {}, {}
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
    try:
        while not stopped.is_set():
            now = time.monotonic()
            for name, command in commands.items():
                child = children.get(name)
                if child is not None and child.poll() is not None:
                    failures[name] = failures.get(name, 0) + 1
                    next_start[name] = now + min(restart_seconds * 2 ** min(failures[name] - 1, 5), 60)
                    print(json.dumps({'service': name, 'outcome': 'exited', 'exit_code': child.returncode}), flush=True)
                    del children[name]
                if name not in children and now >= next_start.get(name, 0):
                    children[name] = subprocess.Popen(command, creationflags=flags)
                    print(json.dumps({'service': name, 'outcome': 'started'}), flush=True)
            stopped.wait(.1)
    finally:
        # Stop accepting new work before stopping workers.
        for name in commands:
            if name in children:
                stop_child(children[name], shutdown_seconds)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('Port must be between 1024 and 65535')
    stopped = threading.Event()
    for signum in (signal.SIGINT, signal.SIGTERM, *([signal.SIGBREAK] if os.name == 'nt' else [])):
        signal.signal(signum, lambda *_: stopped.set())
    try:
        merchant_scope()
        if not os.getenv('WORKER_DATABASE_URL'):
            raise ValueError('Separate outbound worker database URL is required')
        from backend.app import SessionLocal
        from backend.service_worker import validate_database
        validate_database(SessionLocal, 'inbox')
        commands = {'api': [sys.executable, '-m', 'uvicorn', 'backend.app:app', '--host', '127.0.0.1', '--port', str(args.port)]}
        for kind in ('inbox', 'outbound', 'automation'):
            commands[kind] = [sys.executable, '-m', 'backend.service_worker', kind]
        with instance_lock(state_directory() / 'supervisor.lock'):
            supervise(commands, stopped)
    except Exception as error:
        print(json.dumps({'outcome': 'supervisor_rejected', 'error_type': type(error).__name__}), flush=True)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
