from datetime import timedelta

from ..extensions import db
from ..models import MealPlanEntry, RecipeIngredient, ShoppingItem


def merge_ingredients(rows):
    """Add up amounts for the same ingredient and unit.

    rows is a list of (ingredient_id, quantity, unit). Returns a dict like
    {(ingredient_id, unit): total}. Different units stay separate, so
    "2 cup rice" and "1 lb rice" are two lines.
    """
    totals = {}
    for ingredient_id, quantity, unit in rows:
        key = (ingredient_id, unit)
        totals[key] = totals.get(key, 0.0) + quantity
    return {key: round(total, 4) for key, total in totals.items()}


def week_totals(household_id, week_start):
    """Merged ingredient totals for every meal planned in the week."""
    week_end = week_start + timedelta(days=6)
    rows = db.session.execute(
        db.select(
            RecipeIngredient.ingredient_id,
            RecipeIngredient.quantity,
            RecipeIngredient.unit,
        )
        .select_from(RecipeIngredient)
        .join(MealPlanEntry, MealPlanEntry.recipe_id == RecipeIngredient.recipe_id)
        .where(
            MealPlanEntry.household_id == household_id,
            MealPlanEntry.date >= week_start,
            MealPlanEntry.date <= week_end,
        )
    ).all()
    # A recipe planned twice appears twice here, so it is bought twice
    return merge_ingredients((row.ingredient_id, row.quantity, row.unit) for row in rows)


def refresh_shopping_list(household_id, week_start):
    """Bring the saved list in line with the meal plan, keeping checked items checked."""
    totals = week_totals(household_id, week_start)

    existing = db.session.scalars(
        db.select(ShoppingItem).filter_by(household_id=household_id, week_start=week_start)
    ).all()

    kept = {}
    for item in existing:
        key = (item.ingredient_id, item.unit)
        if key in kept or key not in totals:
            db.session.delete(item)  # duplicate, or no longer needed by the plan
        else:
            kept[key] = item

    for key, quantity in totals.items():
        item = kept.get(key)
        if item is not None:
            item.quantity = quantity
        else:
            db.session.add(
                ShoppingItem(
                    household_id=household_id,
                    ingredient_id=key[0],
                    unit=key[1],
                    quantity=quantity,
                    is_checked=False,
                    week_start=week_start,
                )
            )

    db.session.commit()
    return len(totals)
