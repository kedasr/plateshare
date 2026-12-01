from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..extensions import db
from ..models import Ingredient, MealPlanEntry, Recipe, RecipeIngredient
from ..services.conflicts import find_conflicts
from ..units import UNITS, format_quantity, parse_quantity
from .helpers import household_required

bp = Blueprint("recipes", __name__)
bp.add_app_template_filter(format_quantity, "quantity")


def _normalize(name):
    """Lowercase and collapse spaces so "  Peanut   Butter " matches "peanut butter"."""
    return " ".join(name.lower().split())


def _get_recipe_or_404(recipe_id):
    """Only recipes from the logged-in user's own household can be reached."""
    recipe = db.session.execute(
        db.select(Recipe).filter_by(id=recipe_id, household_id=current_user.household_id)
    ).scalar_one_or_none()
    if recipe is None:
        abort(404)
    return recipe


def _sorted_links(recipe):
    return sorted(recipe.ingredient_links, key=lambda link: link.ingredient.name)


def _get_or_create_ingredient(name):
    ingredient = db.session.execute(
        db.select(Ingredient).filter_by(name=name)
    ).scalar_one_or_none()
    if ingredient is None:
        ingredient = Ingredient(name=name)
        db.session.add(ingredient)
    return ingredient


def _read_form():
    """Read and check the recipe form. Returns a dict with the cleaned values."""
    name = request.form.get("name", "").strip()
    instructions = request.form.get("instructions", "").strip()
    servings_raw = request.form.get("servings", "").strip()

    names = request.form.getlist("ingredient_name")
    quantities = request.form.getlist("ingredient_quantity")
    units = request.form.getlist("ingredient_unit")

    errors = []

    if not name:
        errors.append("Recipe name is required.")
    elif len(name) > 150:
        errors.append("Recipe names can be at most 150 characters.")

    try:
        servings = int(servings_raw)
    except ValueError:
        servings = None
    if servings is None or not 1 <= servings <= 100:
        errors.append("Servings must be a whole number from 1 to 100.")

    if len(instructions) > 5000:
        errors.append("Instructions can be at most 5000 characters.")

    rows = []  # what the person typed, so the form can be shown again
    parsed = []  # cleaned (ingredient name, quantity, unit) tuples
    seen = set()
    for index, raw_name in enumerate(names):
        raw_quantity = quantities[index].strip() if index < len(quantities) else ""
        unit = units[index] if index < len(units) else ""
        rows.append({"name": raw_name.strip(), "quantity": raw_quantity, "unit": unit})

        ingredient_name = _normalize(raw_name)
        if not ingredient_name and not raw_quantity:
            continue  # a completely blank row is ignored

        label = "Ingredient row " + str(index + 1)
        if not ingredient_name:
            errors.append(label + ": add an ingredient name.")
            continue
        if len(ingredient_name) > 100:
            errors.append(label + ": the name is too long.")
            continue
        quantity = parse_quantity(raw_quantity)
        if quantity is None:
            errors.append(label + ": enter a quantity like 2, 0.5 or 1/2.")
            continue
        if unit not in UNITS:
            errors.append(label + ": pick a unit from the list.")
            continue
        if ingredient_name in seen:
            errors.append(
                ingredient_name.capitalize() + " is listed more than once. Combine it into one row."
            )
            continue
        seen.add(ingredient_name)
        parsed.append((ingredient_name, quantity, unit))

    if not parsed and not any("Ingredient row" in e or "listed more than once" in e for e in errors):
        errors.append("Add at least one ingredient.")

    return {
        "name": name,
        "instructions": instructions,
        "servings": servings_raw,
        "servings_int": servings,
        "rows": rows,
        "parsed": parsed,
        "errors": errors,
    }


def _apply_ingredients(recipe, parsed):
    """Replace the recipe's ingredient list with the cleaned rows."""
    recipe.ingredient_links.clear()
    db.session.flush()  # run the deletes first so a kept ingredient can be added again
    for ingredient_name, quantity, unit in parsed:
        ingredient = _get_or_create_ingredient(ingredient_name)
        recipe.ingredient_links.append(
            RecipeIngredient(ingredient=ingredient, quantity=quantity, unit=unit)
        )


def _render_form(form, title, action, submit_label, status=200):
    rows = list(form["rows"]) + [{"name": "", "quantity": "", "unit": ""}] * 2
    ingredient_names = db.session.scalars(
        db.select(Ingredient.name).order_by(Ingredient.name)
    ).all()
    html = render_template(
        "recipe_form.html",
        form=form,
        rows=rows,
        units=UNITS,
        ingredient_names=ingredient_names,
        title=title,
        action=action,
        submit_label=submit_label,
    )
    return html, status


@bp.route("/recipes")
@household_required
def index():
    recipes = db.session.scalars(
        db.select(Recipe)
        .filter_by(household_id=current_user.household_id)
        .order_by(Recipe.name)
    ).all()
    return render_template("recipes.html", recipes=recipes)


@bp.route("/recipes/new", methods=["GET", "POST"])
@household_required
def new():
    if request.method == "POST":
        form = _read_form()
        if form["errors"]:
            for message in form["errors"]:
                flash(message, "error")
            return _render_form(form, "New recipe", url_for("recipes.new"), "Save recipe", 400)

        recipe = Recipe(
            household_id=current_user.household_id,
            name=form["name"],
            instructions=form["instructions"],
            servings=form["servings_int"],
        )
        db.session.add(recipe)
        _apply_ingredients(recipe, form["parsed"])
        db.session.commit()

        flash("Recipe saved.", "success")
        return redirect(url_for("recipes.detail", recipe_id=recipe.id))

    blank = {"name": "", "servings": "4", "instructions": "", "rows": []}
    return _render_form(blank, "New recipe", url_for("recipes.new"), "Save recipe")


@bp.route("/recipes/<int:recipe_id>")
@household_required
def detail(recipe_id):
    recipe = _get_recipe_or_404(recipe_id)
    conflicts = find_conflicts(recipe, current_user.household.users)
    return render_template(
        "recipe_detail.html",
        recipe=recipe,
        ingredients=_sorted_links(recipe),
        conflicts=conflicts,
    )


@bp.route("/recipes/<int:recipe_id>/edit", methods=["GET", "POST"])
@household_required
def edit(recipe_id):
    recipe = _get_recipe_or_404(recipe_id)
    action = url_for("recipes.edit", recipe_id=recipe.id)

    if request.method == "POST":
        form = _read_form()
        if form["errors"]:
            for message in form["errors"]:
                flash(message, "error")
            return _render_form(form, "Edit recipe", action, "Save changes", 400)

        recipe.name = form["name"]
        recipe.instructions = form["instructions"]
        recipe.servings = form["servings_int"]
        _apply_ingredients(recipe, form["parsed"])
        db.session.commit()

        flash("Recipe updated.", "success")
        return redirect(url_for("recipes.detail", recipe_id=recipe.id))

    form = {
        "name": recipe.name,
        "servings": str(recipe.servings),
        "instructions": recipe.instructions,
        "rows": [
            {
                "name": link.ingredient.name,
                "quantity": format_quantity(link.quantity),
                "unit": link.unit,
            }
            for link in _sorted_links(recipe)
        ],
    }
    return _render_form(form, "Edit recipe", action, "Save changes")


@bp.route("/recipes/<int:recipe_id>/delete", methods=["POST"])
@household_required
def delete(recipe_id):
    recipe = _get_recipe_or_404(recipe_id)

    # Planned meals that use this recipe would be left pointing at nothing
    planned = db.session.scalar(
        db.select(db.func.count())
        .select_from(MealPlanEntry)
        .where(MealPlanEntry.recipe_id == recipe.id)
    )
    db.session.execute(db.delete(MealPlanEntry).where(MealPlanEntry.recipe_id == recipe.id))
    db.session.delete(recipe)
    db.session.commit()

    message = "Recipe deleted."
    if planned:
        message += " " + str(planned) + " planned meal(s) using it were removed from the meal plan."
    flash(message, "success")
    return redirect(url_for("recipes.index"))
