import click
from flask.cli import with_appcontext

from .extensions import db
from .models import DietaryRestriction, Ingredient

RESTRICTIONS = ["vegetarian", "vegan", "peanut-free", "gluten-free", "dairy-free"]

# ingredient name -> restrictions that the ingredient violates
INGREDIENT_FLAGS = {
    "chicken": ["vegetarian", "vegan"],
    "beef": ["vegetarian", "vegan"],
    "pork": ["vegetarian", "vegan"],
    "fish": ["vegetarian", "vegan"],
    "shrimp": ["vegetarian", "vegan"],
    "egg": ["vegan"],
    "honey": ["vegan"],
    "milk": ["vegan", "dairy-free"],
    "cheese": ["vegan", "dairy-free"],
    "butter": ["vegan", "dairy-free"],
    "yogurt": ["vegan", "dairy-free"],
    "peanuts": ["peanut-free"],
    "peanut butter": ["peanut-free"],
    "wheat flour": ["gluten-free"],
    "bread": ["gluten-free"],
    "pasta": ["gluten-free"],
    "soy sauce": ["gluten-free"],
}


def _get_or_create(model, name):
    obj = db.session.execute(db.select(model).filter_by(name=name)).scalar_one_or_none()
    if obj is None:
        obj = model(name=name)
        db.session.add(obj)
    return obj


def seed_database():
    """Create the starter restrictions and ingredient flags. Safe to run repeatedly."""
    restrictions = {name: _get_or_create(DietaryRestriction, name) for name in RESTRICTIONS}

    for ingredient_name, flagged in INGREDIENT_FLAGS.items():
        ingredient = _get_or_create(Ingredient, ingredient_name)
        for restriction_name in flagged:
            restriction = restrictions[restriction_name]
            if restriction not in ingredient.flags:
                ingredient.flags.append(restriction)

    db.session.commit()


@click.command("seed")
@with_appcontext
def seed_command():
    """Fill the database with starter restrictions and flagged ingredients."""
    seed_database()
    click.echo("Database seeded.")
