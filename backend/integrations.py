"""Server-only, opt-in configuration. No network or payment operations."""
import json
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


class SecretStore(Protocol):
    """Production deployments supply an authorized managed-store implementation."""
    def read(self, name: str) -> str: ...


class ConfigurationError(ValueError):
    def __init__(self):
        super().__init__('Invalid integration configuration')


@dataclass(frozen=True)
class Integration:
    provider: str
    credential: str = field(repr=False)
    enabled: bool = False


def load_configuration(environ=None, store: SecretStore | None = None):
    """Reload on each inspection to support rotation; never log parsed data.

    Local JSON is explicitly selected, bounded, and never recursively discovered.
    Unknown providers are retained as disabled inventory, never executed.
    """
    env = os.environ if environ is None else environ
    try:
        raw = env.get('VELTRA_INTEGRATIONS_JSON', '{"providers":[]}')
        directory = env.get('VELTRA_CREDENTIAL_DIRECTORY')
        if directory:
            if env.get('VELTRA_ENV', 'production') != 'development':
                raise ConfigurationError()
            root = Path(directory)
            if not root.is_absolute() or root.is_symlink():
                raise ConfigurationError()
            path = root / 'integrations.json'
            if path.is_symlink() or path.resolve().parent != root.resolve():
                raise ConfigurationError()
            if os.name != 'nt' and path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
                raise ConfigurationError()
            with path.open('rb') as source:
                data = source.read(65537)
            raw = data.decode('utf-8')
        if len(raw.encode('utf-8')) > 65536:
            raise ConfigurationError()
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ConfigurationError()
                result[key] = value
            return result
        config = json.loads(raw, object_pairs_hook=unique)
        if not isinstance(config, dict) or set(config) != {'providers'}:
            raise ConfigurationError()
        rows = config['providers']
        if not isinstance(rows, list) or len(rows) > 20:
            raise ConfigurationError()
        result = []
        names = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) - {'provider', 'credential_env', 'secret_reference', 'enabled'}:
                raise ConfigurationError()
            name = row.get('provider')
            import re
            if not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,39}', name) or name in names:
                raise ConfigurationError()
            names.add(name)
            if type(row.get('enabled', False)) is not bool:
                raise ConfigurationError()
            # No provider was supplied/verified: activation must fail closed.
            if row.get('enabled', False):
                raise ConfigurationError()
            reference = row.get('credential_env')
            managed = row.get('secret_reference')
            if bool(reference) == bool(managed):
                raise ConfigurationError()
            if reference:
                if not isinstance(reference, str) or not re.fullmatch(r'VELTRA_[A-Z0-9_]+', reference):
                    raise ConfigurationError()
                secret = env.get(reference, '')
            else:
                if not isinstance(managed, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}', managed) or store is None:
                    raise ConfigurationError()
                secret = store.read(managed)
            if not isinstance(secret, str) or len(secret) > 16384 or any(c in secret for c in '\r\n\x00'):
                raise ConfigurationError()
            result.append(Integration(name, secret))
        return result
    except Exception:
        raise ConfigurationError() from None


def integration_status():
    try:
        rows = load_configuration()
    except ConfigurationError:
        return {'providers': [], 'last_error_category': 'configuration_invalid',
                'external_calls_enabled': False, 'livemode': False}
    return {'providers': [{'provider': row.provider, 'configured': bool(row.credential),
              'enabled': False, 'credential_validity': 'unverified',
              'service_availability': 'unknown', 'authorized_capabilities': [],
              'last_successful_verification': None, 'usage': None,
              'rotation_reminder': 'Operator-managed; no rotation date supplied',
              'last_error_category': None} for row in rows],
            'last_error_category': None, 'external_calls_enabled': False,
            'assistant': 'local_deterministic', 'livemode': False}
