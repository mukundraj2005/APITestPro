"""Regression tests for core APITestPro workflows and safety boundaries."""

import csv
import io

import pytest

from validators import validate_assertions, validate_timeout, validate_url
from test_engine.assertions import run_assertions
from analytics import get_analytics
from automation import batch_runner
from database.db import save_request, save_response, save_test_case, save_test_result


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


def test_batch_continues_after_one_case_raises(client, monkeypatch):
    first_request = save_request('Broken case', 'GET', 'http://localhost/mock/bad', {}, {}, '')
    second_request = save_request('Healthy case', 'GET', 'http://localhost/mock/health', {}, {}, '')
    first_case = save_test_case('Broken case', first_request, [])
    second_case = save_test_case('Healthy case', second_request, [])

    def send_or_raise(method, url, **_kwargs):
        if url.endswith('/bad'):
            raise RuntimeError('simulated request adapter failure')
        return {
            'status_code': 200, 'response_time': 1, 'response_body': {'status': 'ok'},
            'response_headers': {}, 'error': None,
        }

    monkeypatch.setattr(batch_runner, 'send_request', send_or_raise)
    results = batch_runner.run_batch([first_case, second_case], delay_ms=0)
    by_name = {item['test_case']: item for item in results}
    assert by_name['Broken case']['passed'] is False
    assert 'adapter failure' in by_name['Broken case']['error']
    assert by_name['Healthy case']['passed'] is True
    assert get_analytics()['tests_run'] == 2
    assert get_analytics()['tests_passed'] == 1


def test_analytics_aggregates_response_and_assertion_records(client):
    fixtures = [
        ('Fast endpoint', 'GET', 'http://localhost/mock/health', 200, 10),
        ('Medium endpoint', 'POST', 'http://localhost/mock/login', 201, 20),
        ('Slow endpoint', 'GET', 'http://localhost/mock/slow', 500, 400),
    ]
    response_ids = []
    for name, method, url, status, elapsed in fixtures:
        request_id = save_request(name, method, url, {}, {}, '')
        response_ids.append(save_response(request_id, status, elapsed, '{}', {}, None))
    save_test_result(1, True, [{'type': 'status_eq', 'passed': True}], response_ids[0])
    save_test_result(2, False, [{'type': 'status_eq', 'passed': False}], response_ids[1])

    data = get_analytics()
    assert data['total_requests'] == 3
    assert data['success'] == 2
    assert data['failed'] == 1
    assert data['avg_time'] == pytest.approx(143.33, abs=0.01)
    assert data['success_rate'] == pytest.approx(66.7)
    assert data['tests_run'] == 2
    assert data['tests_passed'] == 1
    assert data['pass_rate'] == 50.0
    assert {item['code']: item['count'] for item in data['status_breakdown']} == {
        200: 1, 201: 1, 500: 1,
    }
    assert len(data['anomalies']) == 1
    assert data['anomalies'][0]['url'].endswith('/slow')


def test_public_demo_blocks_external_urls(client, monkeypatch):
    monkeypatch.setenv('APITESTPRO_PUBLIC_DEMO', 'true')
    blocked = client.post('/api/send', json={'method': 'GET', 'url': 'https://example.com/users'})
    assert blocked.status_code == 200
    assert blocked.json['status_code'] is None
    assert 'only allows the built-in mock API' in blocked.json['error']
    assert client.post('/api/reset').status_code == 403


def test_public_demo_limits_write_requests_and_batch_size(client, monkeypatch):
    monkeypatch.setenv('APITESTPRO_PUBLIC_DEMO', 'true')
    responses = [client.post('/api/send', json={
        'method': 'GET', 'url': 'http://localhost/mock/health',
    }) for _ in range(16)]
    assert all(response.status_code == 200 for response in responses[:15])
    assert responses[-1].status_code == 429
    assert responses[-1].headers['Retry-After']

    too_many = client.post('/api/batch-run', json={
        'test_case_ids': list(range(1, 12)),
    })
    assert too_many.status_code == 400
    assert 'limited to 10' in too_many.json['error']

