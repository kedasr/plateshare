from app.extensions import db
from app.models import (
    DietaryRestriction,
    Household,
    Ingredient,
    Recipe,
    RecipeIngredient,
    User,
)
from app.seed import seed_database
from app.services.conflicts import find_conflicts, summarize_conflicts


def make_household():
    household = Household(name="Apartment 4B")
    db.session.add(household)
    db.session.commit()
    return household


def make_recipe(household, name, ingredient_names):
    # Look everything up first, then build the objects
    ingredients = []
    for ingredient_name in ingredient_names:
        ingredient = db.session.execute(
            db.select(Ingredient).filter_by(name=ingredient_name)
        ).scalar_one_or_none()
        if ingredient is None:
            ingredient = Ingredient(name=ingredient_name)
        ingredients.append(ingredient)

    recipe = Recipe(name=name, household=household, servings=2)
    for ingredient in ingredients:
        recipe.ingredient_links.append(
            RecipeIngredient(ingredient=ingredient, quantity=1, unit="")
        )
    db.session.add(recipe)
    db.session.commit()
    return recipe


def make_user(household, name, restriction_names):
    restrictions = [
        db.session.execute(db.select(DietaryRestriction).filter_by(name=r)).scalar_one()
        for r in restriction_names
    ]
    user = User(
        name=name, email=name.lower() + "@example.com", password_hash="x", household=household
    )
    user.restrictions = restrictions
    db.session.add(user)
    db.session.commit()
    return user


def test_vegetarian_member_conflicts_with_chicken(app):
    with app.app_context():
        seed_database()
        household = make_household()
        grace = make_user(household, "Grace", ["vegetarian"])
        recipe = make_recipe(household, "Chicken rice", ["chicken", "rice"])

        conflicts = find_conflicts(recipe, [grace])
        assert len(conflicts) == 1
        assert conflicts[0].member == "Grace"
        assert conflicts[0].restriction == "vegetarian"
        assert conflicts[0].ingredients == ["chicken"]


def test_no_restrictions_means_no_conflicts(app):
    with app.app_context():
        seed_database()
        household = make_household()
        ada = make_user(household, "Ada", [])
        recipe = make_recipe(household, "Chicken rice", ["chicken", "rice"])
        assert find_conflicts(recipe, [ada]) == []


def test_recipe_without_flagged_ingredients_is_fine(app):
    with app.app_context():
        seed_database()
        household = make_household()
        grace = make_user(household, "Grace", ["vegetarian", "vegan", "peanut-free"])
        recipe = make_recipe(household, "Plain rice", ["rice", "salt"])
        assert find_conflicts(recipe, [grace]) == []


def test_each_restriction_lists_its_own_ingredients(app):
    with app.app_context():
        seed_database()
        household = make_household()
        grace = make_user(household, "Grace", ["vegan", "dairy-free"])
        recipe = make_recipe(household, "Eggy pasta", ["egg", "butter", "rice"])

        conflicts = {c.restriction: c.ingredients for c in find_conflicts(recipe, [grace])}
        assert conflicts == {"vegan": ["butter", "egg"], "dairy-free": ["butter"]}


def test_conflicts_are_listed_per_member_in_name_order(app):
    with app.app_context():
        seed_database()
        household = make_household()
        zoe = make_user(household, "Zoe", ["peanut-free"])
        grace = make_user(household, "Grace", ["vegetarian"])
        recipe = make_recipe(household, "Peanut chicken", ["chicken", "peanuts"])

        conflicts = find_conflicts(recipe, [zoe, grace])
        assert [c.member for c in conflicts] == ["Grace", "Zoe"]


def test_misspelled_ingredients_are_not_flagged(app):
    # Known limitation: flags match by ingredient name, so "chickn" is not recognized
    with app.app_context():
        seed_database()
        household = make_household()
        grace = make_user(household, "Grace", ["vegetarian"])
        recipe = make_recipe(household, "Typo chicken", ["chickn"])
        assert find_conflicts(recipe, [grace]) == []


def test_summarize_conflicts(app):
    with app.app_context():
        seed_database()
        household = make_household()
        grace = make_user(household, "Grace", ["vegan"])
        recipe = make_recipe(household, "Eggy pasta", ["egg", "butter"])

        summary = summarize_conflicts(find_conflicts(recipe, [grace]))
        assert summary == "Grace (vegan: butter, egg)"
