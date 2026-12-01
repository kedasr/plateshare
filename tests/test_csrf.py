import re

import pytest

from app import create_app
from app.extensions import db
from app.models import User

TOKEN = re.compile(rb'name="csrf_token" value="([^"]+)"')


class CsrfConfig:
    TESTING = True
    SECRET_KEY = "test"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    AUTO_SEED = False
    # CSRF protection is left on, which is the default


@pytest.fixture
def csrf_client():
    app = create_app(CsrfConfig)
    return app.test_client()


def get_token(client, path):
    page = client.get(path)
    match = TOKEN.search(page.data)
    assert match, "no CSRF token found on " + path
    return match.group(1).decode()


def user_count(client):
    with client.application.app_context():
        return db.session.scalar(db.select(db.func.count()).select_from(User))


FORM = {"name": "Ada", "email": "ada@example.com", "password": "password123"}


def test_post_without_a_token_is_rejected(csrf_client):
    response = csrf_client.post("/register", data=FORM)
    assert response.status_code == 400
    assert user_count(csrf_client) == 0


def test_post_with_a_wrong_token_is_rejected(csrf_client):
    csrf_client.get("/register")
    response = csrf_client.post("/register", data=dict(FORM, csrf_token="not-a-real-token"))
    assert response.status_code == 400
    assert user_count(csrf_client) == 0


def test_post_with_a_valid_token_works(csrf_client):
    token = get_token(csrf_client, "/register")
    response = csrf_client.post("/register", data=dict(FORM, csrf_token=token))
    assert response.status_code == 302
    assert user_count(csrf_client) == 1


def test_rejected_post_shows_a_friendly_page(csrf_client):
    response = csrf_client.post("/register", data=FORM)
    assert b"Refresh the page" in response.data


def test_logout_needs_a_token_too(csrf_client):
    token = get_token(csrf_client, "/register")
    csrf_client.post("/register", data=dict(FORM, csrf_token=token))

    assert csrf_client.post("/logout").status_code == 400

    fresh = get_token(csrf_client, "/")
    response = csrf_client.post("/logout", data={"csrf_token": fresh})
    assert response.status_code == 302
    assert b"Log in" in csrf_client.get("/").data


def test_pages_that_only_read_need_no_token(csrf_client):
    assert csrf_client.get("/").status_code == 200
    assert csrf_client.get("/login").status_code == 200
