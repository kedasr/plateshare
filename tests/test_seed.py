from app.extensions import db
from app.models import DietaryRestriction, Ingredient
from app.seed import seed_database


def _count(model):
    return db.session.scalar(db.select(db.func.count()).select_from(model))


def test_seed_creates_restrictions_and_flags(app):
    with app.app_context():
        seed_database()

        names = {r.name for r in db.session.scalars(db.select(DietaryRestriction))}
        assert {"vegetarian", "vegan", "peanut-free", "gluten-free", "dairy-free"} <= names

        chicken = db.session.execute(
            db.select(Ingredient).filter_by(name="chicken")
        ).scalar_one()
        assert "vegetarian" in {r.name for r in chicken.flags}


def test_seed_can_run_twice_without_duplicates(app):
    with app.app_context():
        seed_database()
        restrictions_after_first = _count(DietaryRestriction)
        ingredients_after_first = _count(Ingredient)

        seed_database()
        assert _count(DietaryRestriction) == restrictions_after_first
        assert _count(Ingredient) == ingredients_after_first
