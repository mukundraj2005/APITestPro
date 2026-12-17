"""Regression tests for core APITestPro workflows and safety boundaries."""

import csv
import io

import pytest

from validators import validate_assertions, validate_timeout, validate_url
from test_engine.assertions import run_assertions


@pytest.mark.parametrize('url', [
    'https://example.com/v1/users',
    'localhost:5000/mock/health',
])
def test_valid_urls_are_normalized(url):
    assert validate_url(url)[0] is True


@pytest.mark.parametrize('url', [
    'javascript:alert(1)', 'https://user:pass@example.com',
    'http://example.com:bad/path', 'http://bad host/path',
])
def test_invalid_urls_are_rejected(url):
    assert validate_url(url)[0] is False


@pytest.mark.parametrize('value', [1, 15, '120'])
def test_valid_timeouts(value):
    assert validate_timeout(value)[0] is True


@pytest.mark.parametrize('value', [None, True, 0, 121, 1.5, float('inf'), 'bad'])
def test_invalid_timeouts(value):
    assert validate_timeout(value)[0] is False


def test_assertions_reject_invalid_status_and_unbounded_lists():
    assert validate_assertions([{'type': 'status_eq', 'value': 999}])[0] is False
    assert validate_assertions([{'type': 'no_error'}] * 51)[0] is False


def test_assertion_engine_types():
    response = {
        'status_code': 201, 'response_time': 30,
        'response_body': {'user': {'id': 5}, 'message': 'created'}, 'error': None,
    }
    assertions = [
        {'type': 'status_eq', 'value': 201},
        {'type': 'status_in', 'value': '200, 201'},
        {'type': 'response_time_lt', 'value': 40},
        {'type': 'body_contains_key', 'value': 'user.id'},
        {'type': 'body_contains_text', 'value': 'created'},
        {'type': 'body_value_eq', 'key': 'user.id', 'value': 5},
        {'type': 'no_error'},
    ]
    passed, results = run_assertions(assertions, response)
    assert passed is True
    assert len(results) == 7


def test_health_and_mock_api_endpoints(client):
    assert client.get('/healthz').json['status'] == 'ok'
    users = client.get('/mock/users')
    assert users.status_code == 200
    assert users.json['count'] >= 1
    created = client.post('/mock/users', json={'name': 'Test User', 'email': 'test@example.com'})
    assert created.status_code == 201
    assert client.get(f"/mock/users/{created.json['user']['id']}").status_code == 200
    assert client.post('/mock/reset').status_code == 200
    assert client.get('/mock/users').json['count'] == 4


def test_mock_writes_validate_fields_and_ignore_client_ids(client):
    invalid = client.post('/mock/products', json={'name': '', 'price': -3})
    assert invalid.status_code == 400
    created = client.post('/mock/products', json={'id': 999, 'name': 'Demo', 'price': 10})
    assert created.status_code == 201
    assert created.json['product']['id'] == 6
    assert client.post('/mock/orders', json={'user_id': 999, 'product_id': 1, 'quantity': 1}).status_code == 404


def test_request_history_analytics_and_csv(client):
    sent = client.post('/api/send', json={'method': 'GET', 'url': 'http://localhost/mock/health'})
    assert sent.status_code == 200
    assert sent.json['status_code'] == 200
    assert sent.json['size'] > 0
    assert client.get('/api/history').json[0]['status_code'] == 200
    assert client.get('/api/analytics').json['total_requests'] == 1
    assert client.get('/api/export/pdf').mimetype == 'application/pdf'
    exported = client.get('/api/export/csv')
    rows = list(csv.DictReader(io.StringIO(exported.get_data(as_text=True))))
    assert rows[0]['status_code'] == '200'


def test_test_case_batch_and_invalid_timeout(client):
    request_id = client.post('/api/send', json={'method': 'GET', 'url': 'http://localhost/mock/health'}).json['request_id']
    created = client.post('/api/test-cases', json={
        'name': 'Health assertion', 'request_id': request_id,
        'assertions': [{'type': 'status_eq', 'value': 200}],
    })
    assert created.status_code == 200
    assert client.post('/api/batch-run', json={
        'test_case_ids': [created.json['id']], 'timeout': 3,
    }).json['passed'] == 1
    assert client.post(f"/api/test-cases/{created.json['id']}/run", json={'timeout': 'bad'}).status_code == 400
    assert client.post('/api/batch-run', json={'test_case_ids': 'all'}).status_code == 400


def test_public_demo_blocks_external_urls(client, monkeypatch):
    monkeypatch.setenv('APITESTPRO_PUBLIC_DEMO', 'true')
    blocked = client.post('/api/send', json={'method': 'GET', 'url': 'https://example.com/users'})
    assert blocked.status_code == 200
    assert blocked.json['status_code'] is None
    assert 'only allows the built-in mock API' in blocked.json['error']
    assert client.post('/api/reset').status_code == 403

