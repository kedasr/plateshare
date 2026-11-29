from app.extensions import db
from app.models import User


def _user_count():
    return db.session.scalar(db.select(db.func.count()).select_from(User))


def register(client, name="Ada", email="ada@example.com", password="password123"):
    return client.post(
        "/register", data={"name": name, "email": email, "password": password}
    )


def login(client, email="ada@example.com", password="password123"):
    return client.post("/login", data={"email": email, "password": password})


def test_register_page_loads(client):
    assert client.get("/register").status_code == 200


def test_register_creates_user_with_hashed_password(client, app):
    response = register(client)
    assert response.status_code == 302

    with app.app_context():
        user = db.session.execute(db.select(User)).scalar_one()
        assert user.email == "ada@example.com"
        assert user.password_hash != "password123"
        assert user.check_password("password123")


def test_register_logs_the_user_in(client):
    register(client)
    response = client.get("/")
    assert b"Hi, Ada" in response.data


def test_duplicate_email_is_rejected_even_with_different_case(client, app):
    register(client)
    client.post("/logout")
    response = register(client, name="Other", email="ADA@Example.com")
    assert response.status_code == 400
    with app.app_context():
        assert _user_count() == 1


def test_short_password_is_rejected(client, app):
    response = register(client, password="short")
    assert response.status_code == 400
    with app.app_context():
        assert _user_count() == 0


def test_missing_name_is_rejected(client, app):
    response = register(client, name="   ")
    assert response.status_code == 400
    with app.app_context():
        assert _user_count() == 0


def test_login_with_correct_password(client):
    register(client)
    client.post("/logout")
    response = login(client)
    assert response.status_code == 302
    assert b"Hi, Ada" in client.get("/").data


def test_login_with_wrong_password_fails(client):
    register(client)
    client.post("/logout")
    response = login(client, password="not-the-password")
    assert response.status_code == 401
    assert b"Hi, Ada" not in client.get("/").data


def test_login_with_unknown_email_fails(client):
    response = login(client, email="nobody@example.com")
    assert response.status_code == 401


def test_logout_ends_the_session(client):
    register(client)
    response = client.post("/logout")
    assert response.status_code == 302
    assert b"Hi, Ada" not in client.get("/").data


def test_logout_requires_post(client):
    register(client)
    assert client.get("/logout").status_code == 405


def test_login_ignores_unsafe_next_redirects(client):
    register(client)
    client.post("/logout")
    response = client.post(
        "/login?next=//evil.example.com",
        data={"email": "ada@example.com", "password": "password123"},
    )
    assert response.status_code == 302
    assert "evil.example.com" not in response.headers["Location"]
