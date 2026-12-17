"""
validators.py — Input validation for APITestPro before database writes.

Validates HTTP methods, URLs, test case names, assertion payloads, and
numeric fields. Returns (is_valid, error_message) tuples for API responses.
"""

import json
import math
from urllib.parse import urlsplit

VALID_METHODS = frozenset({'GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS'})
VALID_ASSERTION_TYPES = frozenset({
    'status_eq', 'status_in', 'response_time_lt',
    'body_contains_key', 'body_contains_text', 'body_value_eq', 'no_error',
})
MAX_ASSERTIONS = 50


def validate_method(method):
    """
    Validate HTTP method string.

    Returns:
        tuple: (is_valid, error_message)
    """
    if not method or not isinstance(method, str):
        return False, 'HTTP method is required'
    method = method.strip().upper()
    if method not in VALID_METHODS:
        return False, f'Invalid HTTP method: {method}'
    return True, method


def validate_url(url):
    """
    Validate and normalize URL (add http:// if missing).

    Returns:
        tuple: (is_valid, normalized_url_or_error_message)
    """
    if not url or not isinstance(url, str):
        return False, 'URL is required'
    url = url.strip()
    if not url:
        return False, 'URL cannot be empty'
    if not url.lower().startswith(('http://', 'https://')):
        url = 'http://' + url
    if len(url) > 2048:
        return False, 'URL exceeds maximum length (2048 characters)'
    try:
        parsed = urlsplit(url)
        # Accessing port validates malformed port strings as well.
        _ = parsed.port
        valid = (
            parsed.scheme.lower() in {'http', 'https'}
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
            and not any(ord(ch) < 32 or ch.isspace() for ch in url)
        )
    except ValueError:
        valid = False
    if not valid:
        return False, 'Invalid URL format'
    return True, url


def validate_name(name, field_label='Name'):
    """
    Validate non-empty string names (requests, test cases).

    Returns:
        tuple: (is_valid, error_message)
    """
    if not name or not isinstance(name, str) or not name.strip():
        return False, f'{field_label} is required'
    if len(name.strip()) > 255:
        return False, f'{field_label} must be 255 characters or fewer'
    return True, ''


def validate_collection(collection):
    """
    Validate collection label.

    Returns:
        tuple: (is_valid, error_message)
    """
    if collection is None:
        return True, ''
    if not isinstance(collection, str):
        return False, 'Collection must be a string'
    if len(collection) > 100:
        return False, 'Collection name too long (max 100 characters)'
    return True, ''


def validate_headers_params(data, field_name):
    """
    Validate headers or query params dict.

    Returns:
        tuple: (is_valid, error_message)
    """
    if data is None:
        return True, ''
    if not isinstance(data, dict):
        return False, f'{field_name} must be a JSON object'
    return True, ''


def validate_body(body):
    """
    Validate request body (string or dict); warn on malformed JSON strings.

    Returns:
        tuple: (is_valid, error_message)
    """
    if body is None or body == '':
        return True, ''
    if isinstance(body, dict):
        return True, ''
    if isinstance(body, str):
        stripped = body.strip()
        if not stripped:
            return True, ''
        try:
            json.loads(stripped)
        except (json.JSONDecodeError, ValueError):
            return True, ''  # allow raw text bodies
        return True, ''
    return False, 'Body must be a string or JSON object'


def validate_assertions(assertions):
    """
    Validate list of assertion rule dicts.

    Returns:
        tuple: (is_valid, error_message)
    """
    if assertions is None:
        return True, ''
    if not isinstance(assertions, list):
        return False, 'Assertions must be a list'
    if len(assertions) > MAX_ASSERTIONS:
        return False, f'At most {MAX_ASSERTIONS} assertions are allowed'
    for idx, assertion in enumerate(assertions):
        if not isinstance(assertion, dict):
            return False, f'Assertion #{idx + 1} must be an object'
        atype = assertion.get('type', '')
        if atype not in VALID_ASSERTION_TYPES:
            return False, f'Unknown assertion type: {atype}'
        if atype in ('status_eq', 'status_in', 'response_time_lt') and assertion.get('value') in (None, ''):
            return False, f'Assertion "{atype}" requires a value'
        if atype in ('status_eq', 'status_in'):
            values = str(assertion.get('value')).split(',')
            try:
                codes = [int(value.strip()) for value in values]
                if not codes or any(code < 100 or code > 599 for code in codes):
                    raise ValueError
            except (TypeError, ValueError):
                return False, f'Assertion "{atype}" requires valid HTTP status codes'
        if atype == 'response_time_lt':
            try:
                threshold = float(assertion['value'])
                if not math.isfinite(threshold) or threshold < 0:
                    raise ValueError
            except (TypeError, ValueError):
                return False, 'response_time_lt requires a finite, non-negative number'
        if atype in ('body_value_eq', 'body_contains_key') and not str(assertion.get('key', assertion.get('value', ''))).strip():
            return False, f'{atype} assertion requires a key'
    return True, ''


def validate_timeout(timeout):
    """
    Validate request timeout in seconds.

    Returns:
        tuple: (is_valid, timeout_int_or_error_message)
    """
    try:
        if isinstance(timeout, bool):
            raise ValueError
        numeric = float(timeout)
        if not math.isfinite(numeric) or not numeric.is_integer():
            raise ValueError
        timeout = int(numeric)
    except (TypeError, ValueError):
        return False, 'Timeout must be a number'
    if timeout < 1 or timeout > 120:
        return False, 'Timeout must be between 1 and 120 seconds'
    return True, timeout


def validate_request_id(request_id):
    """
    Validate numeric request ID for test cases.

    Returns:
        tuple: (is_valid, error_message)
    """
    try:
        rid = int(request_id)
    except (TypeError, ValueError):
        return False, 'request_id must be a positive integer'
    if rid < 1:
        return False, 'request_id must be a positive integer'
    return True, ''

