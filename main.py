"""
main.py — Application entry point for APITestPro.

Initializes Flask, registers blueprints, and ensures the SQLite database
is ready before serving requests (including under gunicorn).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask, jsonify

from dashboard.routes import dashboard
from database.db import init_db
from mock_server.routes import mock

app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(__file__), 'dashboard', 'templates'),
    static_folder=os.path.join(os.path.dirname(__file__), 'dashboard', 'static'),
)

app.config["MAX_CONTENT_LENGTH"] = 256 * 1024  # 256 KB request limit
app.register_blueprint(dashboard)
app.register_blueprint(mock)


@app.get('/healthz')
def healthz():
    return jsonify({'status': 'ok', 'application': 'APITestPro'})


@app.errorhandler(413)
def request_entity_too_large(_error):
    return jsonify({'error': 'Request body exceeds the 256 KB demo limit'}), 413


# Initialize database at import time so gunicorn/wsgi workers have schema ready
init_db()

if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("  APITestPro — API Testing & Data Analytics Dashboard")
    print("=" * 60)
    print("  Database initialized")
    print("  Mock API: http://localhost:5000/mock/health")
    print("  Dashboard: http://localhost:5000")
    print("=" * 60 + "\n")
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', '5000')))

