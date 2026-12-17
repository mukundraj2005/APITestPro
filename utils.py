"""
utils.py — Shared helpers for APITestPro routes and automation.
"""

import os


def get_app_base_url():
    """
    Build application base URL for mock/demo links.

    Uses HTTP_HOST when available; falls back to 127.0.0.1:5000 when Flask
    test client omits the port.

    Returns:
        str: Base URL without trailing slash.
    """
    try:
        from flask import has_request_context, request
        if has_request_context():
            host = request.environ.get('HTTP_HOST', '')
            scheme = request.scheme
            if host:
                return f'{scheme}://{host}'.rstrip('/')
            base = request.host_url.rstrip('/')
            if base in ('http://localhost', 'https://localhost'):
                return os.environ.get('APITESTPRO_BASE_URL', 'http://127.0.0.1:5000')
            return base
    except ImportError:
        pass
    return os.environ.get('APITESTPRO_BASE_URL', 'http://127.0.0.1:5000')


def normalize_url(url):
    """
    Ensure URL has http/https scheme and fix localhost without port.

    Args:
        url: Raw URL string.

    Returns:
        str: URL with scheme prefix.
    """
    url = (url or '').strip()
    if url and not url.startswith(('http://', 'https://')):
        url = 'http://' + url
    if url.startswith('http://localhost/') or url.startswith('https://localhost/'):
        port_base = os.environ.get('APITESTPRO_BASE_URL', 'http://127.0.0.1:5000')
        url = url.replace('http://localhost', port_base.rstrip('/'), 1)
        url = url.replace('https://localhost', port_base.rstrip('/'), 1)
    return url


def serialize_response_body(raw_body):
    """
    Convert response body to string for SQLite storage.

    Args:
        raw_body: Parsed JSON, dict, or string from request engine.

    Returns:
        str: Stored body representation.
    """
    import json
    if raw_body is None:
        return ''
    if isinstance(raw_body, str):
        return raw_body
    return json.dumps(raw_body)
