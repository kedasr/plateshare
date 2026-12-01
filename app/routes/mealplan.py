from datetime import date, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..extensions import db
from ..models import MealPlanEntry, Recipe
from ..services.conflicts import find_conflicts, summarize_conflicts
from .helpers import household_required

bp = Blueprint("mealplan", __name__)

MEAL_TYPES = ["breakfast", "lunch", "dinner"]


def week_start_for(day):
    """The Monday of the week that contains the given date."""
    return day - timedelta(days=day.weekday())


def _parse_date(raw):
    try:
        return date.fromisoformat(raw)
    except (TypeError, ValueError):
        return None


def _find_household_recipe(raw_id):
    try:
        recipe_id = int(raw_id)
    except (TypeError, ValueError):
        return None
    return db.session.execute(
        db.select(Recipe).filter_by(id=recipe_id, household_id=current_user.household_id)
    ).scalar_one_or_none()


def _meal_order(entry):
    if entry.meal_type in MEAL_TYPES:
        return MEAL_TYPES.index(entry.meal_type)
    return len(MEAL_TYPES)


def _week_url(day):
    return url_for("mealplan.show", week=week_start_for(day).isoformat())


@bp.route("/meal-plan")
@household_required
def show():
    requested = _parse_date(request.args.get("week"))
    today = date.today()
    week_start = week_start_for(requested or today)
    week_end = week_start + timedelta(days=6)

    entries = db.session.scalars(
        db.select(MealPlanEntry).where(
            MealPlanEntry.household_id == current_user.household_id,
            MealPlanEntry.date >= week_start,
            MealPlanEntry.date <= week_end,
        )
    ).all()

    members = current_user.household.users
    days = []
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        day_entries = sorted(
            (e for e in entries if e.date == day),
            key=lambda e: (_meal_order(e), e.recipe.name),
        )
        days.append(
            {
                "date": day,
                "items": [
                    {"entry": e, "conflicts": find_conflicts(e.recipe, members)}
                    for e in day_entries
                ],
            }
        )

    recipes = db.session.scalars(
        db.select(Recipe)
        .filter_by(household_id=current_user.household_id)
        .order_by(Recipe.name)
    ).all()

    default_date = today if week_start <= today <= week_end else week_start
    return render_template(
        "meal_plan.html",
        days=days,
        recipes=recipes,
        meal_types=MEAL_TYPES,
        week_start=week_start,
        week_end=week_end,
        previous_week=(week_start - timedelta(days=7)).isoformat(),
        next_week=(week_start + timedelta(days=7)).isoformat(),
        default_date=default_date.isoformat(),
    )


@bp.route("/meal-plan/add", methods=["POST"])
@household_required
def add():
    recipe = _find_household_recipe(request.form.get("recipe_id"))
    day = _parse_date(request.form.get("date", "").strip())
    meal_type = request.form.get("meal_type", "")

    errors = []
    if recipe is None:
        errors.append("Pick one of your household's recipes.")
    if day is None:
        errors.append("Pick a valid date.")
    if meal_type not in MEAL_TYPES:
        errors.append("Pick breakfast, lunch, or dinner.")
    if errors:
        for message in errors:
            flash(message, "error")
        return redirect(_week_url(day) if day else url_for("mealplan.show"))

    already_planned = db.session.execute(
        db.select(MealPlanEntry).filter_by(
            household_id=current_user.household_id,
            recipe_id=recipe.id,
            date=day,
            meal_type=meal_type,
        )
    ).first()
    if already_planned:
        flash(recipe.name + " is already planned for that meal.", "error")
        return redirect(_week_url(day))

    entry = MealPlanEntry(
        household_id=current_user.household_id,
        recipe_id=recipe.id,
        date=day,
        meal_type=meal_type,
    )
    db.session.add(entry)
    db.session.commit()

    conflicts = find_conflicts(recipe, current_user.household.users)
    if conflicts:
        flash(
            "Heads up: " + recipe.name + " clashes with dietary needs. "
            + summarize_conflicts(conflicts) + ". It was still added to the plan.",
            "error",
        )
    else:
        flash("Added " + recipe.name + " to the plan.", "success")
    return redirect(_week_url(day))


@bp.route("/meal-plan/<int:entry_id>/delete", methods=["POST"])
@household_required
def delete(entry_id):
    entry = db.session.execute(
        db.select(MealPlanEntry).filter_by(id=entry_id, household_id=current_user.household_id)
    ).scalar_one_or_none()
    if entry is None:
        abort(404)

    week_url = _week_url(entry.date)
    db.session.delete(entry)
    db.session.commit()
    flash("Meal removed from the plan.", "success")
    return redirect(week_url)
