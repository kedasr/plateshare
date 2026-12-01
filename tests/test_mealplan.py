from datetime import date

from app.extensions import db
from app.models import DietaryRestriction, Household, MealPlanEntry, Recipe
from app.routes.mealplan import week_start_for
from app.seed import seed_database

MONDAY = "2026-11-30"
WEDNESDAY = "2026-12-02"
NEXT_WEEK_WEDNESDAY = "2026-12-09"


def register(client, name="Ada", email="ada@example.com", password="password123"):
    return client.post(
        "/register", data={"name": name, "email": email, "password": password}
    )


def setup_household(client, name="Ada", email="ada@example.com", household="Apartment 4B"):
    register(client, name=name, email=email)
    client.post("/household/create", data={"name": household})


def add_roommate(app, name="Grace", email="grace@example.com"):
    with app.app_context():
        code = db.session.execute(db.select(Household)).scalar_one().invite_code
    other = app.test_client()
    register(other, name=name, email=email)
    other.post("/household/join", data={"invite_code": code})
    return other


def add_recipe(client, name="Fried rice", ingredients=None):
    if ingredients is None:
        ingredients = [("2", "cup", "rice")]
    return client.post(
        "/recipes/new",
        data={
            "name": name,
            "servings": "4",
            "instructions": "",
            "ingredient_quantity": [row[0] for row in ingredients],
            "ingredient_unit": [row[1] for row in ingredients],
            "ingredient_name": [row[2] for row in ingredients],
        },
    )


def recipe_id(app, name="Fried rice"):
    with app.app_context():
        return db.session.execute(db.select(Recipe).filter_by(name=name)).scalar_one().id


def add_meal(client, rid, day=WEDNESDAY, meal_type="dinner", **kwargs):
    return client.post(
        "/meal-plan/add",
        data={"recipe_id": str(rid), "date": day, "meal_type": meal_type},
        **kwargs
    )


def entry_count():
    return db.session.scalar(db.select(db.func.count()).select_from(MealPlanEntry))


def seed(app):
    with app.app_context():
        seed_database()


def restriction_id(app, name):
    with app.app_context():
        return db.session.execute(
            db.select(DietaryRestriction).filter_by(name=name)
        ).scalar_one().id


def test_week_starts_on_monday():
    assert week_start_for(date(2026, 12, 2)) == date(2026, 11, 30)
    assert week_start_for(date(2026, 11, 30)) == date(2026, 11, 30)
    assert week_start_for(date(2026, 12, 6)) == date(2026, 11, 30)


def test_meal_plan_requires_login(client):
    response = client.get("/meal-plan")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_meal_plan_needs_a_household(client):
    register(client)
    response = client.get("/meal-plan")
    assert response.status_code == 302
    assert "/household" in response.headers["Location"]


def test_empty_week_loads(client):
    setup_household(client)
    assert client.get("/meal-plan?week=" + MONDAY).status_code == 200


def test_bad_week_value_falls_back_to_the_current_week(client):
    setup_household(client)
    assert client.get("/meal-plan?week=not-a-date").status_code == 200


def test_add_meal_shows_on_the_calendar(client, app):
    setup_household(client)
    add_recipe(client)
    rid = recipe_id(app)
    response = add_meal(client, rid)
    assert response.status_code == 302

    with app.app_context():
        entry = db.session.execute(db.select(MealPlanEntry)).scalar_one()
        assert entry.date == date(2026, 12, 2)
        assert entry.meal_type == "dinner"

    # The recipe name is also in the "Add a meal" dropdown, so look for the
    # link that only a planned meal has
    page = client.get("/meal-plan?week=" + MONDAY).data
    assert ("/recipes/" + str(rid)).encode() in page


def test_meal_only_shows_in_its_own_week(client, app):
    setup_household(client)
    add_recipe(client)
    rid = recipe_id(app)
    add_meal(client, rid)
    link = ("/recipes/" + str(rid)).encode()

    assert link in client.get("/meal-plan?week=" + MONDAY).data
    assert link not in client.get("/meal-plan?week=2026-12-07").data


def test_duplicate_meal_is_not_added_twice(client, app):
    setup_household(client)
    add_recipe(client)
    rid = recipe_id(app)
    add_meal(client, rid)
    add_meal(client, rid)
    with app.app_context():
        assert entry_count() == 1


def test_same_recipe_can_be_planned_for_different_meals(client, app):
    setup_household(client)
    add_recipe(client)
    rid = recipe_id(app)
    add_meal(client, rid, meal_type="lunch")
    add_meal(client, rid, meal_type="dinner")
    with app.app_context():
        assert entry_count() == 2


def test_invalid_meal_details_are_rejected(client, app):
    setup_household(client)
    add_recipe(client)
    rid = recipe_id(app)
    add_meal(client, rid, day="not-a-date")
    add_meal(client, rid, meal_type="midnight snack")
    add_meal(client, 99999)
    client.post("/meal-plan/add", data={"recipe_id": "abc", "date": WEDNESDAY, "meal_type": "dinner"})
    with app.app_context():
        assert entry_count() == 0


def test_conflicting_meal_warns_but_is_still_added(client, app):
    seed(app)
    setup_household(client)
    grace = add_roommate(app)
    grace.post(
        "/profile/restrictions", data={"restrictions": [str(restriction_id(app, "vegetarian"))]}
    )
    add_recipe(client, name="Chicken stir fry", ingredients=[("1", "lb", "chicken"), ("2", "cup", "rice")])

    response = add_meal(client, recipe_id(app, "Chicken stir fry"), follow_redirects=True)
    assert b"Heads up" in response.data
    assert b"Grace" in response.data
    assert b"vegetarian" in response.data

    with app.app_context():
        assert entry_count() == 1

    # The warning is also shown on the calendar itself, not just once
    page = client.get("/meal-plan?week=" + MONDAY).data
    assert b"Grace" in page
    assert b"vegetarian" in page


def test_meal_without_conflicts_has_no_warning(client, app):
    seed(app)
    setup_household(client)
    grace = add_roommate(app)
    grace.post(
        "/profile/restrictions", data={"restrictions": [str(restriction_id(app, "vegetarian"))]}
    )
    add_recipe(client, name="Plain rice", ingredients=[("2", "cup", "rice")])

    response = add_meal(client, recipe_id(app, "Plain rice"), follow_redirects=True)
    assert b"Heads up" not in response.data
    assert b"Added Plain rice" in response.data


def test_warning_updates_when_someone_changes_their_diet(client, app):
    seed(app)
    setup_household(client)
    grace = add_roommate(app)
    add_recipe(client, name="Chicken stir fry", ingredients=[("1", "lb", "chicken")])
    add_meal(client, recipe_id(app, "Chicken stir fry"))
    assert b"vegetarian" not in client.get("/meal-plan?week=" + MONDAY).data

    grace.post(
        "/profile/restrictions", data={"restrictions": [str(restriction_id(app, "vegetarian"))]}
    )
    assert b"vegetarian" in client.get("/meal-plan?week=" + MONDAY).data


def test_remove_meal(client, app):
    setup_household(client)
    add_recipe(client)
    add_meal(client, recipe_id(app))
    with app.app_context():
        entry_id = db.session.execute(db.select(MealPlanEntry)).scalar_one().id

    response = client.post("/meal-plan/" + str(entry_id) + "/delete")
    assert response.status_code == 302
    with app.app_context():
        assert entry_count() == 0


def test_remove_requires_post(client, app):
    setup_household(client)
    add_recipe(client)
    add_meal(client, recipe_id(app))
    with app.app_context():
        entry_id = db.session.execute(db.select(MealPlanEntry)).scalar_one().id
    assert client.get("/meal-plan/" + str(entry_id) + "/delete").status_code == 405


def test_other_households_cannot_see_or_change_a_plan(client, app):
    setup_household(client, name="Ada", household="Ada Place")
    add_recipe(client, name="Secret stew")
    rid = recipe_id(app, "Secret stew")
    add_meal(client, rid)
    with app.app_context():
        entry_id = db.session.execute(db.select(MealPlanEntry)).scalar_one().id

    other = app.test_client()
    setup_household(other, name="Grace", email="grace@example.com", household="Grace Place")

    assert b"Secret stew" not in other.get("/meal-plan?week=" + MONDAY).data
    assert other.post("/meal-plan/" + str(entry_id) + "/delete").status_code == 404

    # Grace cannot plan Ada's recipe either
    add_meal(other, rid, day="2026-12-03")
    with app.app_context():
        assert entry_count() == 1


def test_deleting_a_recipe_removes_its_planned_meals(client, app):
    setup_household(client)
    add_recipe(client)
    rid = recipe_id(app)
    add_meal(client, rid)
    add_meal(client, rid, day="2026-12-03", meal_type="lunch")

    response = client.post("/recipes/" + str(rid) + "/delete", follow_redirects=True)
    assert b"planned meal" in response.data
    with app.app_context():
        assert entry_count() == 0
        assert db.session.scalar(db.select(db.func.count()).select_from(Recipe)) == 0


def test_recipe_page_shows_the_dietary_check(client, app):
    seed(app)
    setup_household(client)
    grace = add_roommate(app)
    grace.post(
        "/profile/restrictions", data={"restrictions": [str(restriction_id(app, "vegetarian"))]}
    )
    add_recipe(client, name="Chicken stir fry", ingredients=[("1", "lb", "chicken")])
    add_recipe(client, name="Plain rice", ingredients=[("2", "cup", "rice")])

    flagged = client.get("/recipes/" + str(recipe_id(app, "Chicken stir fry"))).data
    assert b"Grace" in flagged
    assert b"vegetarian" in flagged

    clear = client.get("/recipes/" + str(recipe_id(app, "Plain rice"))).data
    assert b"No conflicts" in clear
