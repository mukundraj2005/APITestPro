"""
dashboard/routes.py — Flask blueprint: UI and REST API for APITestPro.
"""

import csv
import io
import json
import os
import sys
import time
import threading
from collections import defaultdict, deque

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from flask import Blueprint, Response, jsonify, render_template, request

from analytics import get_analytics
from api.request_engine import send_request
from automation.batch_runner import run_batch
from database.db import (
    get_all_requests,
    get_all_test_cases,
    get_csv_export,
    get_history,
    get_request_by_id,
    reset_data,
    save_request,
    save_response,
    save_test_case,
    save_test_result,
)
from pdf_report import build_pdf_report
from test_engine.assertions import run_assertions
from utils import get_app_base_url, normalize_url, serialize_response_body
from validators import (
    validate_assertions,
    validate_body,
    validate_collection,
    validate_headers_params,
    validate_method,
    validate_name,
    validate_request_id,
    validate_timeout,
    validate_url,
)

dashboard = Blueprint(
    'dashboard',
    __name__,
    template_folder='templates',
    static_folder='static',
)

_PUBLIC_WRITE_LIMITS = {
    'dashboard.api_send': (15, 120, 60),
    'dashboard.api_run_test_case': (15, 120, 60),
    'dashboard.api_create_test_case': (15, 120, 60),
    'dashboard.api_batch_run': (3, 20, 60),
    'dashboard.api_seed_demo': (1, 4, 600),
}
_rate_events = defaultdict(deque)
_rate_lock = threading.Lock()


def _public_demo_enabled():
    return os.environ.get('APITESTPRO_PUBLIC_DEMO', '').strip().lower() in {
        '1', 'true', 'yes', 'on',
    }


@dashboard.before_request
def limit_public_demo_writes():
    """Apply per-client and aggregate limits to public demo write operations."""
    if not _public_demo_enabled() or request.endpoint not in _PUBLIC_WRITE_LIMITS:
        return None

    client_limit, global_limit, window = _PUBLIC_WRITE_LIMITS[request.endpoint]
    # X-Forwarded-For is provided by the hosting proxy. The aggregate bucket
    # remains a backstop if a client forges that header.
    client_ip = request.access_route[0] if request.access_route else request.remote_addr or 'unknown'
    now = time.monotonic()
    keys = ((request.endpoint, 'global'), (request.endpoint, client_ip))

    with _rate_lock:
        for key, limit in zip(keys, (global_limit, client_limit)):
            events = _rate_events[key]
            while events and now - events[0] >= window:
                events.popleft()
            if len(events) >= limit:
                retry_after = max(1, int(window - (now - events[0])))
                response = jsonify({'error': 'Public demo write limit reached. Please retry later.'})
                response.status_code = 429
                response.headers['Retry-After'] = str(retry_after)
                return response

        for key in keys:
            _rate_events[key].append(now)

        # Remove expired client buckets so forged X-Forwarded-For values cannot
        # grow this in-process limiter without bound.
        stale = [key for key, events in _rate_events.items() if not events]
        for key in stale:
            _rate_events.pop(key, None)
    return None


@dashboard.route('/')
def index():
    """Serve main dashboard SPA."""
    return render_template('index.html')


@dashboard.route('/api/send', methods=['POST'])
def api_send():
    """Send HTTP request, persist request/response, return result."""
    data = request.get_json(silent=True) or {}

    ok, method_or_err = validate_method(data.get('method', 'GET'))
    if not ok:
        return jsonify({'error': method_or_err}), 400

    ok, url_or_err = validate_url(data.get('url'))
    if not ok:
        return jsonify({'error': url_or_err}), 400
    url = url_or_err

    ok, err = validate_name(data.get('name') or f"{method_or_err} {url}", 'Request name')
    if not ok:
        return jsonify({'error': err}), 400
    name = (data.get('name') or f"{method_or_err} {url}").strip()

    ok, err = validate_collection(data.get('collection', 'Default'))
    if not ok:
        return jsonify({'error': err}), 400

    headers = data.get('headers', {})
    params = data.get('params', {})
    ok, err = validate_headers_params(headers, 'Headers')
    if not ok:
        return jsonify({'error': err}), 400
    ok, err = validate_headers_params(params, 'Params')
    if not ok:
        return jsonify({'error': err}), 400

    body = data.get('body', '')
    ok, err = validate_body(body)
    if not ok:
        return jsonify({'error': err}), 400

    timeout = 15
    if data.get('timeout') is not None:
        ok, timeout_or_err = validate_timeout(data.get('timeout'))
        if not ok:
            return jsonify({'error': timeout_or_err}), 400
        timeout = timeout_or_err

    response = send_request(
        method_or_err, url, headers=headers, params=params, body=body, timeout=timeout,
    )
    req_id = save_request(
        name, method_or_err, url, headers, params, body,
        data.get('collection', 'Default'),
    )
    save_response(
        req_id,
        response.get('status_code'),
        response.get('response_time'),
        serialize_response_body(response.get('response_body')),
        response.get('response_headers', {}),
        response.get('error'),
    )
    return jsonify({**response, 'request_id': req_id})


@dashboard.route('/api/requests', methods=['GET'])
def api_get_requests():
    """List saved requests with latest response."""
    return jsonify(get_all_requests())


@dashboard.route('/api/requests/<int:req_id>', methods=['GET'])
def api_get_request(req_id):
    """Get single request by id."""
    req = get_request_by_id(req_id)
    if not req:
        return jsonify({'error': 'Request not found'}), 404
    return jsonify(req)


@dashboard.route('/api/test-cases', methods=['GET'])
def api_get_test_cases():
    """List all test cases."""
    return jsonify(get_all_test_cases())


@dashboard.route('/api/test-cases', methods=['POST'])
def api_create_test_case():
    """Create a new test case."""
    data = request.get_json(silent=True) or {}

    ok, err = validate_name(data.get('name'), 'Test case name')
    if not ok:
        return jsonify({'error': err}), 400

    ok, err = validate_request_id(data.get('request_id'))
    if not ok:
        return jsonify({'error': err}), 400

    assertions = data.get('assertions', [])
    ok, err = validate_assertions(assertions)
    if not ok:
        return jsonify({'error': err}), 400

    ok, err = validate_collection(data.get('collection', 'Default'))
    if not ok:
        return jsonify({'error': err}), 400

    if not get_request_by_id(int(data.get('request_id'))):
        return jsonify({'error': 'Associated request not found'}), 404

    tc_id = save_test_case(
        data.get('name').strip(),
        int(data.get('request_id')),
        assertions,
        data.get('collection', 'Default'),
    )
    return jsonify({'id': tc_id, 'message': 'Test case created'})


@dashboard.route('/api/test-cases/<int:tc_id>/run', methods=['POST'])
def api_run_test_case(tc_id):
    """Execute one test case and store results."""
    cases = get_all_test_cases()
    tc = next((c for c in cases if c['id'] == tc_id), None)
    if not tc:
        return jsonify({'error': 'Test case not found'}), 404

    req = get_request_by_id(tc['request_id'])
    if not req:
        return jsonify({'error': 'Associated request not found'}), 404

    url = normalize_url(req['url'])
    headers = json.loads(req.get('headers') or '{}')
    params = json.loads(req.get('params') or '{}')
    body = req.get('body') or ''

    payload = request.get_json(silent=True) or {}
    timeout = 15
    if payload.get('timeout') is not None:
        ok, timeout_or_err = validate_timeout(payload.get('timeout'))
        if not ok:
            return jsonify({'error': timeout_or_err}), 400
        timeout = timeout_or_err

    response = send_request(
        req['method'], url, headers=headers, params=params, body=body, timeout=timeout,
    )
    req_id = save_request(
        req['name'], req['method'], url, headers, params, body,
        req.get('collection', 'Default'),
    )
    resp_id = save_response(
        req_id,
        response.get('status_code'),
        response.get('response_time'),
        serialize_response_body(response.get('response_body')),
        response.get('response_headers', {}),
        response.get('error'),
    )
    assertions = json.loads(tc.get('assertions') or '[]')
    passed, results = run_assertions(assertions, response)
    save_test_result(tc_id, passed, results, resp_id)
    return jsonify({'passed': passed, 'assertions': results, 'response': response})


@dashboard.route('/api/batch-run', methods=['POST'])
def api_batch_run():
    """Run batch automation for selected or all test cases."""
    data = request.get_json(silent=True) or {}
    tc_ids = data.get('test_case_ids')
    if tc_ids is not None and (
        not isinstance(tc_ids, list)
        or any(not isinstance(item, int) or isinstance(item, bool) or item < 1 for item in tc_ids)
    ):
        return jsonify({'error': 'test_case_ids must be a list of positive integers'}), 400
    timeout = data.get('timeout', 15)
    ok, timeout_or_err = validate_timeout(timeout)
    if not ok:
        return jsonify({'error': timeout_or_err}), 400
    timeout = timeout_or_err

    if _public_demo_enabled():
        if tc_ids is None:
            tc_ids = [tc['id'] for tc in get_all_test_cases()[:10]]
        elif len(tc_ids) > 10:
            return jsonify({'error': 'Public demo batches are limited to 10 test cases'}), 400

    results = run_batch(tc_ids, timeout=timeout)
    return jsonify({
        'results': results,
        'total': len(results),
        'passed': sum(1 for r in results if r.get('passed')),
        'failed': sum(1 for r in results if not r.get('passed')),
    })


@dashboard.route('/api/analytics', methods=['GET'])
def api_analytics():
    """Return aggregated analytics for charts and summary panels."""
    return jsonify(get_analytics())


@dashboard.route('/api/history', methods=['GET'])
def api_history():
    """Return request history."""
    try:
        limit = max(1, min(int(request.args.get('limit', 50)), 500))
    except (TypeError, ValueError):
        limit = 50
    return jsonify(get_history(limit))


@dashboard.route('/api/export/csv', methods=['GET'])
def api_export_csv():
    """Download full test history as CSV."""
    try:
        limit = max(1, min(int(request.args.get('limit', 500)), 5000))
    except (TypeError, ValueError):
        limit = 500

    rows = get_csv_export(limit=limit)
    output = io.StringIO()
    fields = [
        'timestamp', 'endpoint', 'method', 'status_code',
        'response_time_ms', 'assertion_result', 'error_message',
    ]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction='ignore')
    writer.writeheader()
    for row in rows:
        writer.writerow({k: ('' if row.get(k) is None else row[k]) for k in fields})
    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=apitestpro_export.csv'},
    )


@dashboard.route('/api/export/pdf', methods=['GET'])
def api_export_pdf():
    """Generate and download PDF analytics summary."""
    try:
        pdf_bytes = build_pdf_report()
    except Exception as exc:
        return jsonify({'error': f'PDF generation failed: {exc}'}), 500
    return Response(
        pdf_bytes,
        mimetype='application/pdf',
        headers={'Content-Disposition': 'attachment; filename=apitestpro_report.pdf'},
    )


@dashboard.route('/api/reset', methods=['POST'])
def api_reset():
    """Clear all stored requests, responses, and tests."""
    if _public_demo_enabled():
        return jsonify({'error': 'Reset is disabled on the public demo.'}), 403
    reset_data()
    return jsonify({'message': 'All data reset successfully'})


@dashboard.route('/api/seed-demo', methods=['POST'])
def api_seed_demo():
    """Seed demo requests and test cases, then run them once."""
    base = get_app_base_url()
    demo_requests = [
        ('GET Health Check', 'GET', f'{base}/mock/health', {}, {}, ''),
        ('GET All Users', 'GET', f'{base}/mock/users', {}, {}, ''),
        ('GET User by ID', 'GET', f'{base}/mock/users/1', {}, {}, ''),
        ('POST Login Success', 'POST', f'{base}/mock/login',
         {'Content-Type': 'application/json'}, {},
         '{"email":"rohan@example.com","password":"password123"}'),
        ('POST Login Fail', 'POST', f'{base}/mock/login',
         {'Content-Type': 'application/json'}, {},
         '{"email":"wrong@example.com","password":"bad"}'),
        ('GET Products', 'GET', f'{base}/mock/products', {}, {}, ''),
        ('GET Orders', 'GET', f'{base}/mock/orders', {}, {}, ''),
        ('GET 404 Error', 'GET', f'{base}/mock/error/404', {}, {}, ''),
        ('GET 500 Error', 'GET', f'{base}/mock/error/500', {}, {}, ''),
        ('POST Create User', 'POST', f'{base}/mock/users',
         {'Content-Type': 'application/json'}, {},
         '{"name":"Test User","email":"test@example.com"}'),
    ]
    created = []
    for name, method, url, headers, params, body in demo_requests:
        rid = save_request(name, method, url, headers, params, body, 'Demo')
        created.append(rid)

    demo_tests = [
        ('Health Check – Status 200', created[0],
         [{'type': 'status_eq', 'value': 200},
          {'type': 'body_contains_key', 'value': 'status'},
          {'type': 'response_time_lt', 'value': 2000}]),
        ('Users List – Valid Response', created[1],
         [{'type': 'status_eq', 'value': 200},
          {'type': 'body_contains_key', 'value': 'users'},
          {'type': 'response_time_lt', 'value': 1000}]),
        ('Login Success Test', created[3],
         [{'type': 'status_eq', 'value': 200},
          {'type': 'body_contains_key', 'value': 'token'},
          {'type': 'body_value_eq', 'key': 'status', 'value': 'success'}]),
        ('Login Fail – Expect 401', created[4],
         [{'type': 'status_eq', 'value': 401},
          {'type': 'body_contains_key', 'value': 'message'}]),
        ('Products – Has Data', created[5],
         [{'type': 'status_eq', 'value': 200},
          {'type': 'body_contains_key', 'value': 'products'}]),
        ('404 Error – Correct Status', created[7],
         [{'type': 'status_eq', 'value': 404},
          {'type': 'body_contains_key', 'value': 'message'}]),
        ('500 Error – Server Error', created[8],
         [{'type': 'status_eq', 'value': 500}]),
    ]
    demo_tc_ids = []
    for name, req_id, assertions in demo_tests:
        demo_tc_ids.append(save_test_case(name, req_id, assertions, 'Demo'))

    if demo_tc_ids:
        run_batch(demo_tc_ids)

    return jsonify({
        'message': 'Demo data seeded and test run completed',
        'requests': len(demo_requests),
        'test_cases': len(demo_tests),
    })

