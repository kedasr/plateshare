from app.extensions import db
from app.models import Household, User
from app.routes.helpers import household_required


def register(client, name="Ada", email="ada@example.com", password="password123"):
    return client.post(
        "/register", data={"name": name, "email": email, "password": password}
    )


def create_household(client, name="Apartment 4B"):
    return client.post("/household/create", data={"name": name})


def household_count():
    return db.session.scalar(db.select(db.func.count()).select_from(Household))


def invite_code_for(name):
    return db.session.execute(
        db.select(Household).filter_by(name=name)
    ).scalar_one().invite_code


def test_household_pages_require_login(client):
    for path in ["/household", "/household/create", "/household/join"]:
        response = client.get(path)
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]


def test_create_household_adds_the_user_as_a_member(client, app):
    register(client)
    response = create_household(client)
    assert response.status_code == 302

    with app.app_context():
        household = db.session.execute(db.select(Household)).scalar_one()
        user = db.session.execute(db.select(User)).scalar_one()
        assert household.name == "Apartment 4B"
        assert len(household.invite_code) == 8
        assert user.household_id == household.id


def test_household_page_shows_name_and_invite_code(client, app):
    register(client)
    create_household(client)
    with app.app_context():
        code = invite_code_for("Apartment 4B")

    page = client.get("/household").data
    assert b"Apartment 4B" in page
    assert code.encode() in page


def test_create_household_requires_a_name(client, app):
    register(client)
    response = create_household(client, name="   ")
    assert response.status_code == 400
    with app.app_context():
        assert household_count() == 0


def test_user_cannot_create_a_second_household(client, app):
    register(client)
    create_household(client)
    response = create_household(client, name="Another place")
    assert response.status_code == 302
    with app.app_context():
        assert household_count() == 1


def test_join_with_invite_code(client, app):
    register(client)
    create_household(client)
    with app.app_context():
        code = invite_code_for("Apartment 4B")

    other = app.test_client()
    register(other, name="Grace", email="grace@example.com")
    response = other.post("/household/join", data={"invite_code": code})
    assert response.status_code == 302

    with app.app_context():
        household = db.session.execute(db.select(Household)).scalar_one()
        assert {u.name for u in household.users} == {"Ada", "Grace"}


def test_invite_code_is_case_insensitive_and_trimmed(client, app):
    register(client)
    create_household(client)
    with app.app_context():
        code = invite_code_for("Apartment 4B")

    other = app.test_client()
    register(other, name="Grace", email="grace@example.com")
    response = other.post(
        "/household/join", data={"invite_code": "  " + code.lower() + "  "}
    )
    assert response.status_code == 302
    with app.app_context():
        grace = db.session.execute(db.select(User).filter_by(name="Grace")).scalar_one()
        assert grace.household_id is not None


def test_join_with_a_bad_code_fails(client, app):
    register(client)
    response = client.post("/household/join", data={"invite_code": "NOPE1234"})
    assert response.status_code == 400
    with app.app_context():
        user = db.session.execute(db.select(User)).scalar_one()
        assert user.household_id is None


def test_members_only_see_their_own_household(client, app):
    register(client, name="Ada")
    create_household(client, name="Ada Place")
    other = app.test_client()
    register(other, name="Grace", email="grace@example.com")
    create_household(other, name="Grace Place")

    with app.app_context():
        ada_code = invite_code_for("Ada Place")

    page = other.get("/household").data
    assert b"Grace Place" in page
    assert b"Ada Place" not in page
    assert ada_code.encode() not in page


def test_leaving_keeps_household_until_last_member_leaves(client, app):
    register(client)
    create_household(client)
    with app.app_context():
        code = invite_code_for("Apartment 4B")

    other = app.test_client()
    register(other, name="Grace", email="grace@example.com")
    other.post("/household/join", data={"invite_code": code})

    other.post("/household/leave")
    with app.app_context():
        grace = db.session.execute(db.select(User).filter_by(name="Grace")).scalar_one()
        assert grace.household_id is None
        assert household_count() == 1

    client.post("/household/leave")
    with app.app_context():
        assert household_count() == 0


def test_leave_requires_post(client):
    register(client)
    assert client.get("/household/leave").status_code == 405


def test_household_required_redirects_users_without_a_household(app, client):
    @app.route("/needs-household")
    @household_required
    def needs_household():
        return "ok"

    register(client)
    response = client.get("/needs-household")
    assert response.status_code == 302
    assert "/household" in response.headers["Location"]

    create_household(client)
    assert client.get("/needs-household").status_code == 200


def test_household_required_redirects_anonymous_users_to_login(app, client):
    @app.route("/needs-household")
    @household_required
    def needs_household():
        return "ok"

    response = client.get("/needs-household")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
