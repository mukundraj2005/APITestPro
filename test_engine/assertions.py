"""
test_engine/assertions.py — Assertion engine for API response validation.

Supports six core assertion types plus connection-error checks:
status_eq, status_in, response_time_lt, body_contains_key,
body_contains_text, body_value_eq, and no_error.
"""

import json


def _get_nested(obj, key):
    """
    Resolve dot-notation keys on nested dicts (e.g. user.email).

    Args:
        obj: Root dict.
        key: Dot-separated path.

    Returns:
        Value at path or None if missing.
    """
    if not key:
        return None
    parts = key.split('.')
    for part in parts:
        if isinstance(obj, dict):
            obj = obj.get(part)
        else:
            return None
    return obj


def run_assertions(assertions, response):
    """
    Run assertion rules against an HTTP response dict.

    Args:
        assertions: List of assertion rule dicts.
        response: Result from request_engine (status_code, response_body, etc.).

    Returns:
        tuple: (all_passed: bool, results: list of per-assertion dicts)
    """
    if not assertions:
        return True, []

    results = []
    all_passed = True

    for assertion in assertions:
        atype = assertion.get('type', '')
        aval = assertion.get('value')
        passed = False
        message = ''

        try:
            if atype == 'status_eq':
                expected = int(aval)
                actual = response.get('status_code')
                if actual is None and response.get('error'):
                    passed = False
                    message = f"Status == {expected}: connection error — {response.get('error')}"
                else:
                    passed = actual == expected
                    message = f"Status == {expected}: got {actual}"

            elif atype == 'status_in':
                codes = [int(c.strip()) for c in str(aval).split(',')]
                actual = response.get('status_code')
                passed = actual in codes if actual is not None else False
                message = f"Status in [{aval}]: got {actual}"

            elif atype == 'response_time_lt':
                rt = response.get('response_time')
                if rt is None:
                    passed = False
                    message = f"Response time < {aval}ms: no timing (request failed)"
                else:
                    passed = rt < float(aval)
                    message = f"Response time < {aval}ms: got {rt}ms"

            elif atype == 'body_contains_key':
                body = response.get('response_body')
                if response.get('error') and body is None:
                    passed = False
                    message = f"Body contains key '{aval}': empty response ({response.get('error')})"
                elif isinstance(body, dict):
                    val = _get_nested(body, str(aval))
                    passed = val is not None
                    message = f"Body contains key '{aval}': {'pass' if passed else 'fail'}"
                elif isinstance(body, str):
                    passed = str(aval) in body
                    message = f"Body contains key '{aval}' in text: {'pass' if passed else 'fail'}"
                else:
                    passed = False
                    message = f"Body contains key '{aval}': empty or null body"

            elif atype == 'body_contains_text':
                body = response.get('response_body')
                if body is None:
                    passed = False
                    message = f"Body contains text '{aval}': empty response"
                else:
                    body_str = json.dumps(body) if not isinstance(body, str) else body
                    passed = str(aval) in body_str
                    message = f"Body contains text '{aval}': {'pass' if passed else 'fail'}"

            elif atype == 'body_value_eq':
                key = assertion.get('key', '')
                body = response.get('response_body')
                if isinstance(body, dict):
                    actual = _get_nested(body, key)
                    passed = str(actual) == str(aval)
                    message = f"body['{key}'] == '{aval}': got '{actual}'"
                elif body is None:
                    passed = False
                    message = f"body['{key}'] check failed: empty response"
                else:
                    passed = False
                    message = f"body['{key}'] check failed: response body is not JSON"

            elif atype == 'no_error':
                err = response.get('error')
                passed = err is None or err == ''
                message = f"No connection error: {'OK' if passed else err}"

            else:
                passed = False
                message = f"Unknown assertion type: '{atype}'"

        except Exception as exc:
            passed = False
            message = f"Assertion error ({atype}): {exc}"

        if not passed:
            all_passed = False

        results.append({'type': atype, 'passed': passed, 'message': message})

    return all_passed, results
