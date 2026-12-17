"""
database/db.py — SQLite persistence layer for APITestPro.

Handles schema initialization, CRUD for requests/responses/test cases,
history queries, and CSV export. Analytics computations live in analytics.py.
"""

import json
import os
import sqlite3

DB_PATH = os.environ.get(
    'APITESTPRO_DB_PATH',
    os.path.join(os.path.dirname(os.path.abspath(__file__)), 'apitestpro.db'),
)


def get_conn():
    """
    Open SQLite connection with row factory for dict-like access.

    Returns:
        sqlite3.Connection: Database connection.
    """
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('PRAGMA busy_timeout = 10000')
    return conn


def init_db():
    """Create tables and seed default collection if missing."""
    os.makedirs(os.path.dirname(DB_PATH) or '.', exist_ok=True)
    conn = get_conn()
    conn.cursor().executescript('''
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            method TEXT NOT NULL,
            url TEXT NOT NULL,
            headers TEXT,
            params TEXT,
            body TEXT,
            collection TEXT DEFAULT 'Default',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS responses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id INTEGER,
            status_code INTEGER,
            response_time REAL,
            response_body TEXT,
            response_headers TEXT,
            error TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(request_id) REFERENCES requests(id));
        CREATE TABLE IF NOT EXISTS test_cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            request_id INTEGER,
            assertions TEXT,
            collection TEXT DEFAULT 'Default',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS test_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_case_id INTEGER,
            passed INTEGER,
            details TEXT,
            response_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS collections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    ''')
    conn.execute(
        "INSERT OR IGNORE INTO collections (name, description) "
        "VALUES ('Default', 'Default collection')"
    )
    conn.commit()
    conn.close()


def save_request(name, method, url, headers, params, body, collection='Default'):
    """
    Insert a new API request record.

    Returns:
        int: New request row id.
    """
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO requests (name, method, url, headers, params, body, collection) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (name, method, url, json.dumps(headers or {}),
         json.dumps(params or {}), body or '', collection or 'Default'),
    )
    req_id = cur.lastrowid
    conn.commit()
    conn.close()
    return req_id


def get_request_by_id(req_id):
    """
    Fetch single request by id.

    Returns:
        dict or None: Request row as dict.
    """
    conn = get_conn()
    row = conn.execute("SELECT * FROM requests WHERE id=?", (req_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_requests():
    """
    List requests with latest response joined (no duplicate rows).

    Returns:
        list: Request dicts with latest status_code and response_time.
    """
    conn = get_conn()
    rows = conn.execute("""
        SELECT r.*, resp.status_code, resp.response_time, resp.error
        FROM requests r
        LEFT JOIN responses resp ON resp.id = (
            SELECT id FROM responses WHERE request_id = r.id
            ORDER BY created_at DESC LIMIT 1)
        ORDER BY r.created_at DESC LIMIT 200
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_response(request_id, status_code, response_time, response_body,
                  response_headers, error=None):
    """
    Store HTTP response for a request.

    Returns:
        int: New response row id.
    """
    conn = get_conn()
    cur = conn.cursor()
    body_text = response_body if response_body is not None else ''
    if not isinstance(body_text, str):
        body_text = json.dumps(body_text)
    cur.execute(
        "INSERT INTO responses "
        "(request_id, status_code, response_time, response_body, response_headers, error) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (request_id, status_code, response_time, body_text,
         json.dumps(response_headers or {}), error),
    )
    resp_id = cur.lastrowid
    conn.commit()
    conn.close()
    return resp_id


def save_test_case(name, request_id, assertions, collection='Default'):
    """
    Create a test case linked to a request.

    Returns:
        int: New test case id.
    """
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO test_cases (name, request_id, assertions, collection) "
        "VALUES (?, ?, ?, ?)",
        (name, request_id, json.dumps(assertions or []), collection or 'Default'),
    )
    tc_id = cur.lastrowid
    conn.commit()
    conn.close()
    return tc_id


def get_all_test_cases():
    """
    List all test cases with linked request metadata.

    Returns:
        list: Test case dicts including method and url.
    """
    conn = get_conn()
    rows = conn.execute("""
        SELECT tc.*, r.name AS req_name, r.method, r.url
        FROM test_cases tc
        LEFT JOIN requests r ON tc.request_id = r.id
        ORDER BY tc.created_at DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_test_result(test_case_id, passed, details, response_id):
    """Persist outcome of a test case run."""
    conn = get_conn()
    conn.execute(
        "INSERT INTO test_results (test_case_id, passed, details, response_id) "
        "VALUES (?, ?, ?, ?)",
        (test_case_id, 1 if passed else 0, json.dumps(details or []), response_id),
    )
    conn.commit()
    conn.close()


def get_history(limit=50):
    """
    Request history with latest response per request.

    Returns:
        list: History rows for UI table.
    """
    conn = get_conn()
    rows = conn.execute("""
        SELECT r.id, r.name, r.method, r.url, r.collection, r.created_at,
               resp.status_code, resp.response_time, resp.error
        FROM requests r
        LEFT JOIN responses resp ON resp.id = (
            SELECT id FROM responses WHERE request_id = r.id
            ORDER BY created_at DESC LIMIT 1)
        ORDER BY r.created_at DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_csv_export(limit=500):
    """
    Full test history for CSV export.

    Columns: timestamp, endpoint, method, status_code, response_time_ms,
    assertion_result, error_message.

    Returns:
        list: Row dicts ready for CSV writer.
    """
    conn = get_conn()
    rows = conn.execute("""
        SELECT resp.created_at AS timestamp,
               r.url AS endpoint,
               r.method,
               resp.status_code,
               resp.response_time AS response_time_ms,
               CASE WHEN tr.passed = 1 THEN 'pass'
                    WHEN tr.passed = 0 THEN 'fail'
                    ELSE '' END AS assertion_result,
               COALESCE(resp.error, '') AS error_message,
               tr.details AS assertion_details
        FROM responses resp
        JOIN requests r ON r.id = resp.request_id
        LEFT JOIN test_results tr ON tr.response_id = resp.id
        ORDER BY resp.created_at DESC
        LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    result = []
    for row in rows:
        item = dict(row)
        if item.get('assertion_details'):
            try:
                details = json.loads(item['assertion_details'])
                failed = [d for d in details if not d.get('passed')]
                if failed and not item.get('error_message'):
                    item['error_message'] = '; '.join(
                        d.get('message', '') for d in failed[:3]
                    )
            except (json.JSONDecodeError, TypeError):
                pass
        item.pop('assertion_details', None)
        result.append(item)
    return result


def reset_data():
    """Clear all runtime data tables (keeps collections)."""
    conn = get_conn()
    for table in ('test_results', 'test_cases', 'responses', 'requests'):
        conn.execute(f"DELETE FROM {table}")
    conn.commit()
    conn.close()

