"""Isolated Flask test configuration."""

import os
import tempfile

_db_dir = tempfile.TemporaryDirectory(prefix='apitestpro-tests-')
os.environ['APITESTPRO_DB_PATH'] = os.path.join(_db_dir.name, 'test.sqlite3')

import pytest

from database.db import init_db, reset_data
from main import app
from dashboard.routes import _rate_events, _rate_lock


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv('APITESTPRO_PUBLIC_DEMO', raising=False)
    init_db()
    reset_data()
    with _rate_lock:
        _rate_events.clear()
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        test_client.post('/mock/reset')
        yield test_client

