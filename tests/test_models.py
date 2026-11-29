from app.extensions import db
from app.models import (
    DietaryRestriction,
    Household,
    Ingredient,
    Recipe,
    RecipeIngredient,
    User,
)


def test_household_gets_an_invite_code(app):
    with app.app_context():
        household = Household(name="Apartment 4B")
        db.session.add(household)
        db.session.commit()
        assert household.invite_code
        assert len(household.invite_code) == 8


def test_invite_codes_are_unique_per_household(app):
    with app.app_context():
        a = Household(name="A")
        b = Household(name="B")
        db.session.add_all([a, b])
        db.session.commit()
        assert a.invite_code != b.invite_code


def test_user_password_is_hashed_and_checked(app):
    with app.app_context():
        user = User(name="Ada", email="ada@example.com")
        user.set_password("password123")
        assert user.password_hash != "password123"
        assert user.check_password("password123")
        assert not user.check_password("wrong-password")


def test_user_can_have_multiple_restrictions(app):
    with app.app_context():
        vegetarian = DietaryRestriction(name="vegetarian")
        peanut_free = DietaryRestriction(name="peanut-free")
        user = User(name="Ada", email="ada@example.com", password_hash="x")
        user.restrictions.extend([vegetarian, peanut_free])
        db.session.add(user)
        db.session.commit()

        assert {r.name for r in user.restrictions} == {"vegetarian", "peanut-free"}
        assert user in vegetarian.users


def test_ingredient_flags_link_to_restrictions(app):
    with app.app_context():
        vegetarian = DietaryRestriction(name="vegetarian")
        chicken = Ingredient(name="chicken")
        chicken.flags.append(vegetarian)
        db.session.add(chicken)
        db.session.commit()

        assert chicken in vegetarian.flagged_ingredients


def test_recipe_stores_ingredients_with_amounts(app):
    with app.app_context():
        household = Household(name="Apartment 4B")
        rice = Ingredient(name="rice")
        recipe = Recipe(name="Fried rice", servings=4, household=household)
        recipe.ingredient_links.append(
            RecipeIngredient(ingredient=rice, quantity=2, unit="cups")
        )
        db.session.add(recipe)
        db.session.commit()

        link = recipe.ingredient_links[0]
        assert link.ingredient.name == "rice"
        assert link.quantity == 2
        assert link.unit == "cups"
        assert recipe in household.recipes
