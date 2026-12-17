"""
pdf_report.py — PDF summary report generation using ReportLab.
"""

import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from analytics import get_pdf_summary


def build_pdf_report():
    """
    Generate PDF bytes for APITestPro analytics summary.

    Returns:
        bytes: PDF document content.
    """
    data = get_pdf_summary()
    summary = data['summary']
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=48,
        leftMargin=48,
        topMargin=48,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'Title',
        parent=styles['Heading1'],
        fontSize=20,
        spaceAfter=12,
        textColor=colors.HexColor('#0d47a1'),
    )
    body_style = styles['Normal']
    story = []

    story.append(Paragraph('APITestPro — Analytics Summary Report', title_style))
    story.append(Paragraph(
        f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
        body_style,
    ))
    story.append(Spacer(1, 0.25 * inch))

    # Summary statistics table
    story.append(Paragraph('Summary Statistics', styles['Heading2']))
    metrics = [
        ['Metric', 'Value'],
        ['Total tests run (responses)', str(summary.get('total_requests', 0))],
        ['Average response time (ms)', str(summary.get('avg_time', 0))],
        ['HTTP success rate (%)', str(summary.get('success_rate', 0))],
        ['Test assertion pass rate (%)', str(summary.get('pass_rate', 0))],
        ['Test cases executed', str(summary.get('tests_run', 0))],
    ]
    fastest = summary.get('fastest') or {}
    slowest = summary.get('slowest') or {}
    if fastest:
        metrics.append([
            'Fastest endpoint',
            f"{fastest.get('method', '')} {fastest.get('url', '')} ({fastest.get('avg_time', 0)} ms)",
        ])
    if slowest:
        metrics.append([
            'Slowest endpoint',
            f"{slowest.get('method', '')} {slowest.get('url', '')} ({slowest.get('avg_time', 0)} ms)",
        ])
    story.append(_styled_table(metrics))
    story.append(Spacer(1, 0.2 * inch))

    # Status code distribution
    story.append(Paragraph('Status Code Distribution', styles['Heading2']))
    dist_rows = [['Status Code', 'Count']]
    for item in data.get('status_distribution', []):
        dist_rows.append([str(item.get('code', '')), str(item.get('count', 0))])
    story.append(_styled_table(dist_rows))
    story.append(Spacer(1, 0.2 * inch))

    # 7-day trend
    story.append(Paragraph('7-Day Performance Trend', styles['Heading2']))
    trend_rows = [['Date', 'Requests', 'Success', 'Avg Time (ms)']]
    for day in data.get('seven_day_trend', []):
        trend_rows.append([
            str(day.get('day', '')),
            str(day.get('total', 0)),
            str(day.get('success', 0)),
            str(day.get('avg_time', 0)),
        ])
    if len(trend_rows) == 1:
        trend_rows.append(['No data in last 7 days', '-', '-', '-'])
    story.append(_styled_table(trend_rows))
    story.append(Spacer(1, 0.2 * inch))

    # Endpoint averages
    story.append(Paragraph('Average Response Time by Endpoint', styles['Heading2']))
    ep_rows = [['Method', 'Endpoint', 'Avg (ms)', 'Calls']]
    for ep in data.get('endpoint_avg_times', []):
        ep_rows.append([
            str(ep.get('method', '')),
            str(ep.get('url', ''))[:60],
            str(ep.get('avg_time', 0)),
            str(ep.get('call_count', 0)),
        ])
    if len(ep_rows) == 1:
        ep_rows.append(['-', 'No endpoint data', '-', '-'])
    story.append(_styled_table(ep_rows))
    story.append(Spacer(1, 0.2 * inch))

    # Anomalies
    story.append(Paragraph('Anomaly Detection (>2× avg response time)', styles['Heading2']))
    anomaly_rows = [['Method', 'Endpoint', 'Avg (ms)']]
    for a in data.get('anomalies', []):
        anomaly_rows.append([
            str(a.get('method', '')),
            str(a.get('url', ''))[:60],
            str(a.get('avg_time', 0)),
        ])
    if len(anomaly_rows) == 1:
        anomaly_rows.append(['-', 'No anomalies detected', '-'])
    story.append(_styled_table(anomaly_rows))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def _styled_table(rows):
    """
    Build a styled ReportLab table.

    Args:
        rows: List of row lists (first row is header).

    Returns:
        Table: Styled table flowable.
    """
    table = Table(rows, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a2233')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f1f5f9')]),
    ]))
    return table
