import os
import re
import sys

import pytest
from cryptography.fernet import Fernet

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app          # noqa: E402
from db import get_db               # noqa: E402
from seed import PASSWORD, seed     # noqa: E402


class Browser:
    """A test client that fills in forms like a real browser (with the CSRF token)."""

    def __init__(self, app):
        self.client = app.test_client()

    def get(self, url, **kw):
        return self.client.get(url, **kw)

    def post(self, url, data=None, page="/login"):
        html = self.client.get(page, follow_redirects=True).text
        token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
        return self.client.post(url, data={**(data or {}), "csrf_token": token},
                                follow_redirects=True)

    def login(self, username, password=PASSWORD):
        return self.post("/login", {"username": username, "password": password})


@pytest.fixture
def make_app(tmp_path):
    """make_app() has all defences ON. make_app("csrf") has that one OFF."""
    def make(*off):
        app = create_app(
            off, TESTING=True,
            SECRET_KEY=os.environ.get("SECRET_KEY") or "only-for-local-tests",
            ENCRYPTION_KEY=Fernet.generate_key(),
            DATABASE=str(tmp_path / "test.db"), UPLOAD_FOLDER=str(tmp_path / "uploads"))
        with app.app_context():
            app.alice_key = seed()
        return app
    return make


@pytest.fixture
def query():
    def run(app, sql):
        with app.app_context():
            return get_db().execute(sql).fetchall()
    return run


FORM = {"company": "Test Co", "role": "Intern", "status": "Applied",
        "deadline": "2027-03-01", "private_notes": "salary 999"}


@pytest.fixture
def form():
    return dict(FORM)
