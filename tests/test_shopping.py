from app.extensions import db
from app.models import Household, Ingredient, MealPlanEntry, Recipe, ShoppingItem

MONDAY = "2026-11-30"
WEDNESDAY = "2026-12-02"
THURSDAY = "2026-12-03"
NEXT_MONDAY = "2026-12-07"
NEXT_WEDNESDAY = "2026-12-09"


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


def add_recipe(client, name, ingredients):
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


def recipe_id(app, name):
    with app.app_context():
        return db.session.execute(db.select(Recipe).filter_by(name=name)).scalar_one().id


def plan(client, app, recipe_name, day=WEDNESDAY, meal_type="dinner"):
    return client.post(
        "/meal-plan/add",
        data={"recipe_id": str(recipe_id(app, recipe_name)), "date": day, "meal_type": meal_type},
    )


def item_for(ingredient_name):
    return db.session.execute(
        db.select(ShoppingItem)
        .join(Ingredient, ShoppingItem.ingredient_id == Ingredient.id)
        .where(Ingredient.name == ingredient_name)
    ).scalar_one()


def item_count():
    return db.session.scalar(db.select(db.func.count()).select_from(ShoppingItem))


def test_shopping_list_requires_login(client):
    response = client.get("/shopping-list")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_shopping_list_needs_a_household(client):
    register(client)
    response = client.get("/shopping-list")
    assert response.status_code == 302
    assert "/household" in response.headers["Location"]


def test_empty_week_says_nothing_is_planned(client):
    setup_household(client)
    response = client.get("/shopping-list?week=" + MONDAY)
    assert response.status_code == 200
    assert b"No meals are planned" in response.data


def test_bad_week_value_falls_back_to_the_current_week(client):
    setup_household(client)
    assert client.get("/shopping-list?week=nonsense").status_code == 200


def test_ingredients_from_different_meals_are_merged(client, app):
    setup_household(client)
    add_recipe(client, "Fried rice", [("2", "cup", "rice"), ("1", "lb", "chicken")])
    add_recipe(client, "Egg bowl", [("1", "cup", "rice"), ("3", "", "egg")])
    plan(client, app, "Fried rice", WEDNESDAY)
    plan(client, app, "Egg bowl", THURSDAY)

    page = client.get("/shopping-list?week=" + MONDAY).data
    assert b"3 cup rice" in page
    assert b"1 lb chicken" in page
    assert b"3 egg" in page

    with app.app_context():
        assert item_count() == 3
        assert item_for("rice").quantity == 3.0
        assert item_for("rice").unit == "cup"


def test_a_recipe_planned_twice_is_bought_twice(client, app):
    setup_household(client)
    add_recipe(client, "Fried rice", [("2", "cup", "rice")])
    plan(client, app, "Fried rice", WEDNESDAY, "lunch")
    plan(client, app, "Fried rice", WEDNESDAY, "dinner")

    page = client.get("/shopping-list?week=" + MONDAY).data
    assert b"4 cup rice" in page


def test_different_units_are_separate_lines(client, app):
    setup_household(client)
    add_recipe(client, "Fried rice", [("2", "cup", "rice")])
    add_recipe(client, "Rice sack", [("1", "lb", "rice")])
    plan(client, app, "Fried rice", WEDNESDAY)
    plan(client, app, "Rice sack", THURSDAY)

    page = client.get("/shopping-list?week=" + MONDAY).data
    assert b"2 cup rice" in page
    assert b"1 lb rice" in page
    with app.app_context():
        assert item_count() == 2


def test_only_meals_from_that_week_are_included(client, app):
    setup_household(client)
    add_recipe(client, "Fried rice", [("2", "cup", "rice")])
    plan(client, app, "Fried rice", NEXT_WEDNESDAY)

    this_week = client.get("/shopping-list?week=" + MONDAY).data
    assert b"No meals are planned" in this_week
    next_week = client.get("/shopping-list?week=" + NEXT_MONDAY).data
    assert b"2 cup rice" in next_week


def test_checking_an_item_off_and_back(client, app):
    setup_household(client)
    add_recipe(client, "Fried rice", [("2", "cup", "rice")])
    plan(client, app, "Fried rice")
    client.get("/shopping-list?week=" + MONDAY)
    with app.app_context():
        item_id = item_for("rice").id

    response = client.post("/shopping-list/" + str(item_id) + "/toggle")
    assert response.status_code == 302
    with app.app_context():
        assert item_for("rice").is_checked is True
    assert b"In the cart" in client.get("/shopping-list?week=" + MONDAY).data

    client.post("/shopping-list/" + str(item_id) + "/toggle")
    with app.app_context():
        assert item_for("rice").is_checked is False


def test_checked_items_stay_checked_when_the_list_refreshes(client, app):
    setup_household(client)
    add_recipe(client, "Fried rice", [("2", "cup", "rice")])
    add_recipe(client, "Rice pudding", [("1", "cup", "rice")])
    plan(client, app, "Fried rice", WEDNESDAY)
    client.get("/shopping-list?week=" + MONDAY)
    with app.app_context():
        item_id = item_for("rice").id
    client.post("/shopping-list/" + str(item_id) + "/toggle")

    # Planning another meal changes the amount, but the item stays checked
    plan(client, app, "Rice pudding", THURSDAY)
    client.get("/shopping-list?week=" + MONDAY)
    with app.app_context():
        rice = item_for("rice")
        assert rice.quantity == 3.0
        assert rice.is_checked is True


def test_removing_a_meal_removes_its_ingredients(client, app):
    setup_household(client)
    add_recipe(client, "Saffron rice", [("1", "pinch", "saffron")])
    plan(client, app, "Saffron rice")
    assert b"saffron" in client.get("/shopping-list?week=" + MONDAY).data

    with app.app_context():
        entry_id = db.session.execute(db.select(MealPlanEntry)).scalar_one().id
    client.post("/meal-plan/" + str(entry_id) + "/delete")

    page = client.get("/shopping-list?week=" + MONDAY).data
    assert b"saffron" not in page
    with app.app_context():
        assert item_count() == 0


def test_toggle_requires_post(client, app):
    setup_household(client)
    add_recipe(client, "Fried rice", [("2", "cup", "rice")])
    plan(client, app, "Fried rice")
    client.get("/shopping-list?week=" + MONDAY)
    with app.app_context():
        item_id = item_for("rice").id
    assert client.get("/shopping-list/" + str(item_id) + "/toggle").status_code == 405


def test_roommates_share_one_list(client, app):
    setup_household(client)
    grace = add_roommate(app)
    add_recipe(client, "Fried rice", [("2", "cup", "rice")])
    plan(client, app, "Fried rice")
    client.get("/shopping-list?week=" + MONDAY)
    with app.app_context():
        item_id = item_for("rice").id

    assert b"2 cup rice" in grace.get("/shopping-list?week=" + MONDAY).data
    grace.post("/shopping-list/" + str(item_id) + "/toggle")
    with app.app_context():
        assert item_for("rice").is_checked is True


def test_other_households_cannot_see_or_change_a_list(client, app):
    setup_household(client, name="Ada", household="Ada Place")
    add_recipe(client, "Saffron rice", [("1", "pinch", "saffron")])
    plan(client, app, "Saffron rice")
    client.get("/shopping-list?week=" + MONDAY)
    with app.app_context():
        item_id = item_for("saffron").id

    other = app.test_client()
    setup_household(other, name="Grace", email="grace@example.com", household="Grace Place")

    assert b"saffron" not in other.get("/shopping-list?week=" + MONDAY).data
    assert other.post("/shopping-list/" + str(item_id) + "/toggle").status_code == 404
    with app.app_context():
        assert item_for("saffron").is_checked is False
