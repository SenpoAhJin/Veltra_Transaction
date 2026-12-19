"""Redacted provider-neutral alert boundary and local operator sink."""
import json
import os
from pathlib import Path
from typing import Protocol
from datetime import datetime, timezone

CODES=frozenset({'auth_failure_rate','recovery_failure_rate','key_rotation_failed','worker_not_ready',
                 'backlog','dead_letters','database_unhealthy','integrity_failed','backup_failed','billing_failures'})


class AlertSink(Protocol):
    def emit(self, event: dict): ...


def alert(sink: AlertSink, code: str, count: int):
    if code not in CODES or type(count) is not int or not 0<=count<=10**12:
        raise ValueError('Invalid redacted alert')
    sink.emit({'code':code,'count':count,'time':datetime.now(timezone.utc).isoformat()})


class LocalAlertSink:
    """Explicitly configured local file; contains no payloads, tokens or contacts."""
    def __init__(self,directory):
        from veltra.private_storage import private_directory
        self.directory=private_directory(directory)

    def emit(self,event):
        if (set(event)!={'code','count','time'} or event['code'] not in CODES
                or type(event['count']) is not int or not 0<=event['count']<=10**12):
            raise ValueError('Unexpected alert fields')
        event={**event,'time':datetime.fromisoformat(event['time']).isoformat()}
        path=self.directory/'alerts.jsonl'
        if path.is_symlink():raise ValueError('Symlink alert sink refused')
        fd=os.open(path,os.O_WRONLY|os.O_APPEND|os.O_CREAT,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            stream.write(json.dumps(event)+'\n');stream.flush();os.fsync(stream.fileno())
