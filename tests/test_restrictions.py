from app.extensions import db
from app.models import DietaryRestriction, User
from app.seed import seed_database


def register(client, name="Ada", email="ada@example.com", password="password123"):
    return client.post(
        "/register", data={"name": name, "email": email, "password": password}
    )


def seed_and_get_ids(app, *names):
    with app.app_context():
        seed_database()
        return [
            db.session.execute(
                db.select(DietaryRestriction).filter_by(name=name)
            ).scalar_one().id
            for name in names
        ]


def my_restriction_names(app):
    with app.app_context():
        user = db.session.execute(db.select(User)).scalar_one()
        return {r.name for r in user.restrictions}


def test_restrictions_page_requires_login(client):
    response = client.get("/profile/restrictions")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_restrictions_page_lists_the_options(client, app):
    seed_and_get_ids(app, "vegetarian")
    register(client)
    page = client.get("/profile/restrictions").data
    assert b"vegetarian" in page
    assert b"peanut-free" in page


def test_saving_restrictions(client, app):
    veg_id, pf_id = seed_and_get_ids(app, "vegetarian", "peanut-free")
    register(client)

    response = client.post(
        "/profile/restrictions", data={"restrictions": [str(veg_id), str(pf_id)]}
    )
    assert response.status_code == 302
    assert my_restriction_names(app) == {"vegetarian", "peanut-free"}


def test_saving_again_replaces_the_old_choices(client, app):
    veg_id, pf_id = seed_and_get_ids(app, "vegetarian", "peanut-free")
    register(client)
    client.post("/profile/restrictions", data={"restrictions": [str(veg_id), str(pf_id)]})

    client.post("/profile/restrictions", data={"restrictions": [str(pf_id)]})
    assert my_restriction_names(app) == {"peanut-free"}


def test_unchecking_everything_clears_restrictions(client, app):
    (veg_id,) = seed_and_get_ids(app, "vegetarian")
    register(client)
    client.post("/profile/restrictions", data={"restrictions": [str(veg_id)]})

    client.post("/profile/restrictions", data={})
    assert my_restriction_names(app) == set()


def test_unknown_restriction_id_is_rejected(client, app):
    (veg_id,) = seed_and_get_ids(app, "vegetarian")
    register(client)
    client.post("/profile/restrictions", data={"restrictions": [str(veg_id)]})

    response = client.post("/profile/restrictions", data={"restrictions": ["99999"]})
    assert response.status_code == 400
    assert my_restriction_names(app) == {"vegetarian"}


def test_non_numeric_restriction_id_is_rejected(client, app):
    seed_and_get_ids(app, "vegetarian")
    register(client)
    response = client.post("/profile/restrictions", data={"restrictions": ["abc"]})
    assert response.status_code == 400


def test_household_page_shows_member_restrictions(client, app):
    (veg_id,) = seed_and_get_ids(app, "vegetarian")
    register(client)
    client.post("/household/create", data={"name": "Apartment 4B"})
    client.post("/profile/restrictions", data={"restrictions": [str(veg_id)]})

    page = client.get("/household").data
    assert b"vegetarian" in page
