"""
analytics.py — Data analysis and reporting logic for APITestPro.

Computes dashboard metrics, trend series, endpoint comparisons, anomaly
detection, and pass/fail breakdowns. Database access is via database.db.
"""

from database.db import get_conn


def get_analytics():
    """
    Build full analytics payload for dashboard and API.

    Returns:
        dict: Summary stats, chart series, anomalies, and endpoint metrics.
    """
    conn = get_conn()
    try:
        total = _scalar(conn, "SELECT COUNT(*) FROM responses")
        success = _scalar(
            conn,
            "SELECT COUNT(*) FROM responses WHERE status_code BETWEEN 200 AND 299",
        )
        failed = _scalar(
            conn,
            "SELECT COUNT(*) FROM responses WHERE status_code >= 400 OR error IS NOT NULL",
        )
        avg_time = _scalar(
            conn,
            "SELECT AVG(response_time) FROM responses WHERE error IS NULL",
        ) or 0
        tests_run = _scalar(conn, "SELECT COUNT(*) FROM test_results")
        tests_passed = _scalar(conn, "SELECT COUNT(*) FROM test_results WHERE passed=1")

        pass_rate = round(tests_passed / tests_run * 100, 1) if tests_run else 0
        success_rate = round(success / total * 100, 1) if total else 0

        response_times = _rows(
            conn,
            """
            SELECT response_time AS time, created_at
            FROM responses WHERE error IS NULL
            ORDER BY created_at DESC LIMIT 50
            """,
        )

        status_breakdown = _rows(
            conn,
            """
            SELECT status_code AS code, COUNT(*) AS count
            FROM responses GROUP BY status_code ORDER BY count DESC
            """,
        )

        status_distribution = _status_distribution(conn)

        seven_day_trend = _rows(
            conn,
            """
            SELECT DATE(created_at) AS day,
                   COUNT(*) AS total,
                   SUM(CASE WHEN status_code BETWEEN 200 AND 299 THEN 1 ELSE 0 END) AS success,
                   ROUND(AVG(response_time), 2) AS avg_time
            FROM responses
            WHERE created_at >= DATE('now', '-7 days')
            GROUP BY DATE(created_at)
            ORDER BY day ASC
            """,
        )

        endpoint_avg_times = _rows(
            conn,
            """
            SELECT r.url, r.method,
                   ROUND(AVG(resp.response_time), 2) AS avg_time,
                   COUNT(*) AS call_count
            FROM responses resp
            JOIN requests r ON r.id = resp.request_id
            WHERE resp.error IS NULL
            GROUP BY r.url, r.method
            ORDER BY avg_time DESC
            LIMIT 20
            """,
        )

        endpoint_pass_fail = _endpoint_pass_fail(conn)

        fastest, slowest = _fastest_slowest(endpoint_avg_times)

        anomalies = []
        if avg_time > 0:
            anomalies = _rows(
                conn,
                """
                SELECT r.url, r.method,
                       ROUND(AVG(resp.response_time), 2) AS avg_time,
                       COUNT(*) AS call_count
                FROM responses resp
                JOIN requests r ON r.id = resp.request_id
                WHERE resp.error IS NULL
                GROUP BY r.url, r.method
                HAVING avg_time > ?
                ORDER BY avg_time DESC
                """,
                (avg_time * 2,),
            )

        return {
            'total_requests': total,
            'success': success,
            'failed': failed,
            'avg_time': round(avg_time, 2),
            'success_rate': success_rate,
            'tests_run': tests_run,
            'tests_passed': tests_passed,
            'pass_rate': pass_rate,
            'response_times': list(reversed(response_times)),
            'status_breakdown': status_breakdown,
            'status_distribution': status_distribution,
            'seven_day_trend': seven_day_trend,
            'endpoint_avg_times': endpoint_avg_times,
            'endpoint_pass_fail': endpoint_pass_fail,
            'anomalies': anomalies,
            'fastest_endpoint': fastest,
            'slowest_endpoint': slowest,
        }
    finally:
        conn.close()


def get_pdf_summary():
    """
    Compact statistics for PDF report generation.

    Returns:
        dict: Key metrics and tabular data for ReportLab rendering.
    """
    data = get_analytics()
    return {
        'summary': {
            'total_requests': data['total_requests'],
            'avg_time': data['avg_time'],
            'success_rate': data['success_rate'],
            'pass_rate': data['pass_rate'],
            'tests_run': data['tests_run'],
            'fastest': data.get('fastest_endpoint'),
            'slowest': data.get('slowest_endpoint'),
        },
        'status_distribution': data['status_distribution'],
        'seven_day_trend': data['seven_day_trend'],
        'endpoint_avg_times': data['endpoint_avg_times'][:10],
        'anomalies': data['anomalies'],
    }


def _scalar(conn, query, params=()):
    """Execute query returning single numeric value."""
    row = conn.execute(query, params).fetchone()
    return row[0] if row else 0


def _rows(conn, query, params=()):
    """Execute query and return list of dicts."""
    return [dict(r) for r in conn.execute(query, params).fetchall()]


def _status_distribution(conn):
    """
    Count responses for standard status codes used in bar chart.

    Returns:
        list: Dicts with code and count for 200, 201, 400, 404, 500.
    """
    codes = (200, 201, 400, 404, 500)
    result = []
    for code in codes:
        count = _scalar(
            conn,
            "SELECT COUNT(*) FROM responses WHERE status_code = ?",
            (code,),
        )
        result.append({'code': code, 'count': count})
    return result


def _endpoint_pass_fail(conn):
    """
    Pass vs fail counts grouped by endpoint URL.

    Returns:
        list: Dicts with url, passed, failed for pie charts.
    """
    return _rows(
        conn,
        """
        SELECT r.url AS endpoint,
               SUM(CASE WHEN tr.passed = 1 THEN 1 ELSE 0 END) AS passed,
               SUM(CASE WHEN tr.passed = 0 THEN 1 ELSE 0 END) AS failed
        FROM test_results tr
        JOIN responses resp ON resp.id = tr.response_id
        JOIN requests r ON r.id = resp.request_id
        GROUP BY r.url
        HAVING (passed + failed) > 0
        ORDER BY (passed + failed) DESC
        LIMIT 15
        """,
    )


def _fastest_slowest(endpoint_avg_times):
    """
    Pick fastest and slowest endpoints from avg time list.

    Returns:
        tuple: (fastest_dict, slowest_dict) or (None, None).
    """
    if not endpoint_avg_times:
        return None, None
    sorted_eps = sorted(endpoint_avg_times, key=lambda x: x.get('avg_time', 0))
    fastest = {
        'url': sorted_eps[0].get('url'),
        'method': sorted_eps[0].get('method'),
        'avg_time': sorted_eps[0].get('avg_time'),
    }
    slowest = {
        'url': sorted_eps[-1].get('url'),
        'method': sorted_eps[-1].get('method'),
        'avg_time': sorted_eps[-1].get('avg_time'),
    }
    return fastest, slowest
