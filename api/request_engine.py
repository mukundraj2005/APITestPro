"""
api/request_engine.py — HTTP client for sending API requests and normalizing results.
"""

import json
import os
import time
from urllib.parse import urlparse

import requests


def _try_internal_mock_request(method, url, headers, params, body):
    """
  Route /mock/* calls through Flask test client when app is importable.

  Enables batch tests without a separate HTTP listener on port 5000.

  Returns:
      dict or None: Result dict if handled internally, else None.
  """
    parsed = urlparse(url)
    if not parsed.path.startswith('/mock'):
        return None
    try:
        from main import app
        client = app.test_client()
        kwargs = {'headers': headers or {}, 'query_string': params or {}}
        if body and method.upper() in ('POST', 'PUT', 'PATCH'):
            if isinstance(body, dict):
                kwargs['json'] = body
            elif isinstance(body, str) and body.strip():
                try:
                    kwargs['json'] = json.loads(body)
                except (json.JSONDecodeError, ValueError):
                    kwargs['data'] = body
        start = time.time()
        resp = client.open(
            path=parsed.path,
            method=method.upper(),
            **kwargs,
        )
        elapsed = round((time.time() - start) * 1000, 2)
        try:
            resp_body = resp.get_json()
        except Exception:
            resp_body = resp.get_data(as_text=True) or None
        return {
            'status_code': resp.status_code,
            'response_time': elapsed,
            'response_body': resp_body,
            'response_headers': dict(resp.headers),
            'error': None,
            'size': len(resp.get_data() or b''),
        }
    except Exception:
        return None


def send_request(method, url, headers=None, params=None, body=None, timeout=15):
    """
    Send an HTTP request and return a structured result dict.

    Handles empty responses, timeouts, malformed JSON, and connection errors
    without raising to callers.

    Args:
        method: HTTP verb (GET, POST, etc.).
        url: Full URL including scheme.
        headers: Optional request headers dict.
        params: Optional query parameters dict.
        body: Request body (str or dict) for write methods.
        timeout: Seconds before timeout.

    Returns:
        dict: status_code, response_time (ms), response_body, response_headers,
              error, size — error is set on failure paths.
    """
    headers = headers or {}
    params = params or {}

    result = {
        'status_code': None,
        'response_time': None,
        'response_body': None,
        'response_headers': {},
        'error': None,
        'size': 0,
    }

    if not url or not str(url).strip():
        result['error'] = 'Invalid URL: URL is required'
        return result

    public_demo = os.environ.get('APITESTPRO_PUBLIC_DEMO', '').strip().lower() in {'1', 'true', 'yes', 'on'}
    if public_demo:
        parsed = urlparse(str(url))
        if not parsed.path.startswith('/mock/'):
            result['error'] = (
                'This public portfolio demo only allows the built-in mock API endpoints. '
                'Run APITestPro locally to test external APIs.'
            )
            return result

    internal = _try_internal_mock_request(method, url, headers, params, body)
    if public_demo and internal is None:
        result['error'] = 'The requested built-in mock API endpoint is unavailable.'
        return result
    if internal is not None:
        return internal

    try:
        start = time.time()
        kwargs = {
            'headers': headers,
            'params': params,
            'timeout': timeout,
            'verify': True,
        }

        if body and method.upper() in ('POST', 'PUT', 'PATCH'):
            if isinstance(body, dict):
                kwargs['json'] = body
            elif isinstance(body, str) and body.strip():
                try:
                    kwargs['json'] = json.loads(body)
                except (json.JSONDecodeError, ValueError):
                    kwargs['data'] = body.encode('utf-8') if isinstance(body, str) else body

        resp = requests.request(method.upper(), url, **kwargs)
        elapsed = round((time.time() - start) * 1000, 2)

        result['status_code'] = resp.status_code
        result['response_time'] = elapsed
        result['response_headers'] = dict(resp.headers)
        result['size'] = len(resp.content or b'')

        if not resp.content:
            result['response_body'] = None
            result['error'] = result.get('error') or (
                'Empty response body' if resp.status_code >= 400 else None
            )
        else:
            try:
                result['response_body'] = resp.json()
            except (json.JSONDecodeError, ValueError):
                text = resp.text
                result['response_body'] = text if text else None

    except requests.exceptions.ConnectionError:
        result['error'] = (
            f"Connection Error: Could not reach {url}. Is the server running?"
        )
    except requests.exceptions.Timeout:
        result['error'] = f"Timeout: No response within {timeout}s"
    except requests.exceptions.MissingSchema:
        result['error'] = 'Invalid URL: Must start with http:// or https://'
    except requests.exceptions.InvalidURL:
        result['error'] = f'Invalid URL format: {url}'
    except requests.exceptions.RequestException as exc:
        result['error'] = f'Request failed: {exc}'
    except Exception as exc:
        result['error'] = f'Unexpected error: {exc}'

    return result
