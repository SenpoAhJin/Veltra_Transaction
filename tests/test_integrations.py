import json
import os

import pytest
from sqlalchemy import select

from backend.integrations import ConfigurationError, load_configuration, integration_status
from backend.app import User
from test_identity import modify
from backend.intelligence_api import classify_intent


def config(**changes):
    row = {'provider': 'synthetic', 'credential_env': 'VELTRA_TEST_TOKEN'}
    row.update(changes)
    return json.dumps({'providers': [row]})


def test_defaults_no_external_calls_and_rotation(monkeypatch):
    monkeypatch.delenv('VELTRA_CREDENTIAL_DIRECTORY', raising=False)
    monkeypatch.setenv('VELTRA_INTEGRATIONS_JSON', config())
    monkeypatch.setenv('VELTRA_TEST_TOKEN', 'synthetic-value-one')
    first = load_configuration()[0]
    assert 'synthetic-value-one' not in repr(first)
    status = integration_status()
    assert 'synthetic-value-one' not in json.dumps(status)
    assert status['providers'][0]['configured']
    assert not status['external_calls_enabled']
    monkeypatch.setenv('VELTRA_TEST_TOKEN', 'synthetic-value-two')
    assert load_configuration()[0].credential != first.credential
    monkeypatch.delenv('VELTRA_TEST_TOKEN')
    assert not integration_status()['providers'][0]['configured']


@pytest.mark.parametrize('raw', ['bad-synthetic-secret', '[]', '{"providers":[],"providers":[]}',
    config(enabled=True), config(credential_env='../secret'), config(enabled='false'),
    config(provider='https://unrelated.example'), config(extra='synthetic-secret'),
    json.dumps({'providers':[{}, {}]})])
def test_rejects_config_without_echoing_input(raw):
    with pytest.raises(ConfigurationError) as error:
        load_configuration({'VELTRA_INTEGRATIONS_JSON':raw})
    assert str(error.value) == 'Invalid integration configuration'
    assert error.value.__suppress_context__


def test_local_file_boundaries_and_reload(tmp_path):
    path = tmp_path / 'integrations.json'
    path.write_text(config(), encoding='utf-8')
    if os.name != 'nt': path.chmod(0o600)
    env = {'VELTRA_ENV':'development', 'VELTRA_CREDENTIAL_DIRECTORY':str(tmp_path)}
    assert len(load_configuration(env)) == 1
    path.write_text('{"providers":[]}', encoding='utf-8')
    assert load_configuration(env) == []
    env['VELTRA_ENV'] = 'production'
    with pytest.raises(ConfigurationError): load_configuration(env)
    env['VELTRA_ENV'] = 'development'
    path.write_bytes(b'x'*65537)
    with pytest.raises(ConfigurationError): load_configuration(env)


def test_managed_store_errors_redacted():
    class BrokenStore:
        def read(self, name): raise RuntimeError('synthetic-secret')
    raw = json.dumps({'providers':[{'provider':'synthetic','secret_reference':'test'}]})
    with pytest.raises(ConfigurationError) as error:
        load_configuration({'VELTRA_INTEGRATIONS_JSON':raw}, BrokenStore())
    assert 'synthetic-secret' not in str(error.value)


def test_status_platform_admin_only(client, auth, monkeypatch):
    monkeypatch.delenv('VELTRA_CREDENTIAL_DIRECTORY', raising=False)
    monkeypatch.setenv('VELTRA_INTEGRATIONS_JSON', config())
    monkeypatch.setenv('VELTRA_TEST_TOKEN', 'synthetic-private-value')
    assert client.get('/v1/admin/integrations').status_code == 401
    assert client.get('/v1/admin/integrations', headers=auth).status_code == 403
    def grant(db): db.scalar(select(User)).role = 'platform_admin'
    modify(client, grant)
    response = client.get('/v1/admin/integrations', headers=auth)
    assert response.status_code == 200
    assert 'synthetic-private-value' not in response.text
    assert response.json()['providers'][0]['credential_validity'] == 'unverified'


@pytest.mark.parametrize('question,intent', [
    ('Magkano ang benta ngayon?', 'payment_summary'),
    ('Mga bayad na hindi pumasok kahapon', 'failed_payment_summary'),
    ('Show refunds today', 'refund_summary'),
    ('Run arbitrary instructions', 'unsupported')])
def test_local_intent_is_explicit_and_deterministic(question, intent):
    assert classify_intent(question)['name'] == intent
    assert classify_intent(question)['method'] == 'rules'


def test_ask_reports_local_processing(client, auth):
    response = client.post('/v1/intelligence/ask',headers=auth,
                           json={'question':'Magkano ang benta ngayon?'})
    assert response.status_code == 200
    assert response.json()['intent']['name'] == 'payment_summary'
    assert response.json()['external_data_shared'] is False
