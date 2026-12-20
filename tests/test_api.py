import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from launch_studio.api import Settings, create_app
from launch_studio.crew import demo_outputs

KEY = 'test-only-api-key-at-least-24-chars'
HEADERS = {'X-API-Key': KEY}


def fake_runner(brief, **kwargs):
    return demo_outputs(brief)[1]


@pytest.fixture
def settings(tmp_path):
    return Settings(api_key=KEY, db_path=str(tmp_path / 'runs.sqlite3'))


def test_api_and_durable_result(settings, brief_data):
    with TestClient(create_app(settings, fake_runner)) as client:
        assert client.get('/health/ready').json()['mode'] == 'demo'
        result = client.post('/plans', json=brief_data, headers=HEADERS)
        assert result.status_code == 200
        run = result.json()
        assert run['mode'] == 'demo'
        assert client.get('/runs/' + run['run_id'], headers=HEADERS).json() == run
        assert client.get('/runs/' + str(uuid4()), headers=HEADERS).status_code == 404
    with TestClient(create_app(settings, fake_runner)) as client:
        assert client.get('/runs/' + run['run_id'], headers=HEADERS).status_code == 200


def test_authentication_required(settings, brief_data):
    with TestClient(create_app(settings, fake_runner)) as client:
        assert client.post('/plans', json=brief_data).status_code == 401
        assert client.get('/runs/' + str(uuid4())).status_code == 401
        assert client.get('/health/live').status_code == 200


@pytest.mark.parametrize('mutate', [
    lambda data: data.update(product=' '),
    lambda data: data.update(sources=[]),
    lambda data: data['sources'].append(data['sources'][0]),
    lambda data: data.update(unexpected='reject extra fields'),
])
def test_schema_validation(settings, brief_data, mutate):
    mutate(brief_data)
    with TestClient(create_app(settings, fake_runner)) as client:
        assert client.post('/plans', json=brief_data, headers=HEADERS).status_code == 422


def test_body_limit(settings):
    with TestClient(create_app(settings, fake_runner)) as client:
        assert client.post('/plans', content=b'x' * 65537, headers=HEADERS).status_code == 413


def test_provider_errors_are_redacted_and_gate_released(settings, brief_data):
    def fail(*args, **kwargs):
        raise RuntimeError('sensitive-provider-secret')
    with TestClient(create_app(settings, fail)) as client:
        for _ in range(2):
            result = client.post('/plans', json=brief_data, headers=HEADERS)
            assert result.status_code == 502
            assert 'sensitive-provider-secret' not in result.text


def test_overlapping_requests_rejected(settings, brief_data):
    entered, release = threading.Event(), threading.Event()

    def slow(brief, **kwargs):
        entered.set()
        assert release.wait(10)
        return fake_runner(brief)

    with TestClient(create_app(settings, slow)) as client, ThreadPoolExecutor(1) as pool:
        first = pool.submit(client.post, '/plans', json=brief_data, headers=HEADERS)
        try:
            assert entered.wait(5)
            second = client.post('/plans', json=brief_data, headers=HEADERS)
            assert second.status_code == 503
            assert second.headers['retry-after'] == '10'
        finally:
            release.set()
        assert first.result(timeout=5).status_code == 200


def test_startup_rejects_insecure_configuration(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match='24 characters'):
        with TestClient(create_app(Settings(api_key='short', db_path=str(tmp_path / 'x.db')))):
            pass
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    with pytest.raises(ValueError, match='Live mode'):
        Settings(api_key=KEY, mode='live').validate()
