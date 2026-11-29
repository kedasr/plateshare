from app.extensions import db
from app.models import Household, Ingredient, Recipe, RecipeIngredient


def register(client, name="Ada", email="ada@example.com", password="password123"):
    return client.post(
        "/register", data={"name": name, "email": email, "password": password}
    )


def setup_user_with_household(client, name="Ada", email="ada@example.com", household="Apartment 4B"):
    register(client, name=name, email=email)
    client.post("/household/create", data={"name": household})


def recipe_form(name="Fried rice", servings="4", instructions="Cook it.", ingredients=None):
    if ingredients is None:
        ingredients = [("2", "cup", "rice"), ("3", "", "egg")]
    return {
        "name": name,
        "servings": servings,
        "instructions": instructions,
        "ingredient_quantity": [row[0] for row in ingredients],
        "ingredient_unit": [row[1] for row in ingredients],
        "ingredient_name": [row[2] for row in ingredients],
    }


def add_recipe(client, **kwargs):
    return client.post("/recipes/new", data=recipe_form(**kwargs))


def only_recipe_id(app):
    with app.app_context():
        return db.session.execute(db.select(Recipe)).scalar_one().id


def count(model):
    return db.session.scalar(db.select(db.func.count()).select_from(model))


def test_recipe_pages_require_login(client):
    for path in ["/recipes", "/recipes/new"]:
        response = client.get(path)
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]


def test_recipes_need_a_household(client):
    register(client)
    response = client.get("/recipes")
    assert response.status_code == 302
    assert "/household" in response.headers["Location"]


def test_add_recipe_with_ingredients(client, app):
    setup_user_with_household(client)
    response = add_recipe(client, ingredients=[("2", "cup", "  Rice "), ("3", "", "EGG")])
    assert response.status_code == 302

    with app.app_context():
        recipe = db.session.execute(db.select(Recipe)).scalar_one()
        assert recipe.name == "Fried rice"
        assert recipe.servings == 4
        assert recipe.instructions == "Cook it."
        links = {link.ingredient.name: link for link in recipe.ingredient_links}
        assert set(links) == {"rice", "egg"}
        assert links["rice"].quantity == 2.0
        assert links["rice"].unit == "cup"
        assert links["egg"].unit == ""


def test_quantities_can_be_fractions(client, app):
    setup_user_with_household(client)
    add_recipe(client, ingredients=[("1 1/2", "cup", "rice"), ("1/2", "tsp", "salt")])
    with app.app_context():
        recipe = db.session.execute(db.select(Recipe)).scalar_one()
        links = {link.ingredient.name: link.quantity for link in recipe.ingredient_links}
        assert links == {"rice": 1.5, "salt": 0.5}


def test_blank_ingredient_rows_are_ignored(client, app):
    setup_user_with_household(client)
    response = add_recipe(client, ingredients=[("2", "cup", "rice"), ("", "", ""), ("", "cup", "")])
    assert response.status_code == 302
    with app.app_context():
        recipe = db.session.execute(db.select(Recipe)).scalar_one()
        assert len(recipe.ingredient_links) == 1


def test_same_ingredient_is_shared_between_recipes(client, app):
    setup_user_with_household(client)
    add_recipe(client, name="Fried rice", ingredients=[("2", "cup", "rice")])
    add_recipe(client, name="Rice pudding", ingredients=[("1", "cup", "Rice")])
    with app.app_context():
        assert count(Recipe) == 2
        assert count(Ingredient) == 1


def test_recipe_name_is_required(client, app):
    setup_user_with_household(client)
    response = add_recipe(client, name="   ")
    assert response.status_code == 400
    with app.app_context():
        assert count(Recipe) == 0


def test_recipe_needs_at_least_one_ingredient(client, app):
    setup_user_with_household(client)
    response = add_recipe(client, ingredients=[("", "", "")])
    assert response.status_code == 400
    with app.app_context():
        assert count(Recipe) == 0


def test_bad_quantities_are_rejected(client, app):
    setup_user_with_household(client)
    for bad in ["abc", "0", "-2"]:
        response = add_recipe(client, ingredients=[(bad, "cup", "rice")])
        assert response.status_code == 400
    with app.app_context():
        assert count(Recipe) == 0


def test_quantity_without_a_name_is_rejected(client, app):
    setup_user_with_household(client)
    response = add_recipe(client, ingredients=[("2", "cup", "")])
    assert response.status_code == 400


def test_unknown_unit_is_rejected(client, app):
    setup_user_with_household(client)
    response = add_recipe(client, ingredients=[("2", "bananas", "rice")])
    assert response.status_code == 400


def test_duplicate_ingredient_in_one_recipe_is_rejected(client, app):
    setup_user_with_household(client)
    response = add_recipe(client, ingredients=[("1", "cup", "rice"), ("2", "cup", "Rice")])
    assert response.status_code == 400
    with app.app_context():
        assert count(Recipe) == 0


def test_bad_servings_are_rejected(client, app):
    setup_user_with_household(client)
    for bad in ["0", "abc", "", "101"]:
        response = add_recipe(client, servings=bad)
        assert response.status_code == 400
    with app.app_context():
        assert count(Recipe) == 0


def test_failed_form_keeps_what_was_typed(client):
    setup_user_with_household(client)
    response = add_recipe(client, name="Fried rice", ingredients=[("abc", "cup", "rice")])
    assert response.status_code == 400
    assert b"Fried rice" in response.data
    assert b"abc" in response.data


def test_recipe_list_shows_household_recipes(client):
    setup_user_with_household(client)
    add_recipe(client, name="Fried rice")
    page = client.get("/recipes").data
    assert b"Fried rice" in page


def test_recipe_detail_shows_ingredients_and_instructions(client, app):
    setup_user_with_household(client)
    add_recipe(client, instructions="Stir everything together.")
    page = client.get("/recipes/" + str(only_recipe_id(app))).data
    assert b"rice" in page
    assert b"egg" in page
    assert b"Stir everything together." in page


def test_edit_form_is_prefilled(client, app):
    setup_user_with_household(client)
    add_recipe(client)
    page = client.get("/recipes/" + str(only_recipe_id(app)) + "/edit").data
    assert b"Fried rice" in page
    assert b'value="rice"' in page


def test_edit_replaces_ingredients_and_fields(client, app):
    setup_user_with_household(client)
    add_recipe(client)
    recipe_id = only_recipe_id(app)

    response = client.post(
        "/recipes/" + str(recipe_id) + "/edit",
        data=recipe_form(
            name="Chicken rice",
            servings="2",
            ingredients=[("1", "lb", "chicken"), ("5", "cup", "rice")],
        ),
    )
    assert response.status_code == 302

    with app.app_context():
        recipe = db.session.get(Recipe, recipe_id)
        assert recipe.name == "Chicken rice"
        assert recipe.servings == 2
        links = {link.ingredient.name: link.quantity for link in recipe.ingredient_links}
        assert links == {"chicken": 1.0, "rice": 5.0}


def test_failed_edit_changes_nothing(client, app):
    setup_user_with_household(client)
    add_recipe(client)
    recipe_id = only_recipe_id(app)

    response = client.post(
        "/recipes/" + str(recipe_id) + "/edit",
        data=recipe_form(name="Changed", ingredients=[("abc", "cup", "rice")]),
    )
    assert response.status_code == 400
    with app.app_context():
        assert db.session.get(Recipe, recipe_id).name == "Fried rice"


def test_delete_recipe_removes_its_ingredient_rows(client, app):
    setup_user_with_household(client)
    add_recipe(client)
    recipe_id = only_recipe_id(app)

    response = client.post("/recipes/" + str(recipe_id) + "/delete")
    assert response.status_code == 302
    with app.app_context():
        assert count(Recipe) == 0
        assert count(RecipeIngredient) == 0
        assert count(Ingredient) == 2  # the shared ingredient names stay


def test_delete_requires_post(client, app):
    setup_user_with_household(client)
    add_recipe(client)
    assert client.get("/recipes/" + str(only_recipe_id(app)) + "/delete").status_code == 405


def test_other_households_cannot_see_edit_or_delete_a_recipe(client, app):
    setup_user_with_household(client, name="Ada", household="Ada Place")
    add_recipe(client, name="Secret stew")
    recipe_id = only_recipe_id(app)

    other = app.test_client()
    setup_user_with_household(other, name="Grace", email="grace@example.com", household="Grace Place")

    assert b"Secret stew" not in other.get("/recipes").data
    url = "/recipes/" + str(recipe_id)
    assert other.get(url).status_code == 404
    assert other.get(url + "/edit").status_code == 404
    assert other.post(url + "/edit", data=recipe_form(name="Hacked")).status_code == 404
    assert other.post(url + "/delete").status_code == 404

    with app.app_context():
        assert db.session.get(Recipe, recipe_id).name == "Secret stew"


def test_roommates_share_the_same_recipes(client, app):
    setup_user_with_household(client, name="Ada")
    add_recipe(client, name="Fried rice")
    with app.app_context():
        code = db.session.execute(db.select(Household)).scalar_one().invite_code

    other = app.test_client()
    register(other, name="Grace", email="grace@example.com")
    other.post("/household/join", data={"invite_code": code})

    assert b"Fried rice" in other.get("/recipes").data
    assert other.get("/recipes/" + str(only_recipe_id(app))).status_code == 200
