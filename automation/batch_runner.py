"""
automation/batch_runner.py — Sequential batch execution of API test cases.
"""

import json
import time

from api.request_engine import send_request
from database.db import (
    get_all_test_cases,
    get_request_by_id,
    save_request,
    save_response,
    save_test_result,
)
from test_engine.assertions import run_assertions
from utils import normalize_url, serialize_response_body


def run_batch(test_case_ids=None, delay_ms=200, timeout=15):
    """
    Run test cases in sequence and persist each result.

    Args:
        test_case_ids: Optional list of test case ids; None runs all.
        delay_ms: Pause between tests in milliseconds.
        timeout: HTTP timeout in seconds.

    Returns:
        list: Per-test result dicts with pass/fail and assertion details.
    """
    all_cases = get_all_test_cases()
    if test_case_ids:
        id_set = set(test_case_ids)
        cases = [c for c in all_cases if c['id'] in id_set]
    else:
        cases = all_cases

    results = []
    for index, tc in enumerate(cases):
        try:
            req = get_request_by_id(tc['request_id'])
            if not req:
                raise LookupError('Associated request not found')

            url = normalize_url(req['url'])
            headers = json.loads(req.get('headers') or '{}')
            params = json.loads(req.get('params') or '{}')
            body = req.get('body') or ''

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
            passed, assertion_results = run_assertions(assertions, response)
            save_test_result(tc['id'], passed, assertion_results, resp_id)

            results.append({
                'test_case_id': tc['id'],
                'test_case': tc['name'],
                'method': req['method'],
                'url': url,
                'status_code': response.get('status_code'),
                'response_time': response.get('response_time'),
                'passed': passed,
                'assertions': assertion_results,
                'error': response.get('error'),
            })
        except Exception as exc:
            message = f'Test case could not be completed: {exc}'
            try:
                save_test_result(
                    tc.get('id'), False,
                    [{'type': 'execution_error', 'passed': False, 'message': message}],
                    None,
                )
            except Exception:
                # Keep later batch items running even if persistence is also unavailable.
                pass
            results.append({
                'test_case_id': tc.get('id'),
                'test_case': tc.get('name', 'Unknown test case'),
                'passed': False,
                'assertions': [],
                'error': message,
            })
        if index < len(cases) - 1 and delay_ms > 0:
            time.sleep(delay_ms / 1000)

    return results

