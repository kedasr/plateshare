from datetime import date, timedelta

from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user

from ..extensions import db
from ..models import MealPlanEntry, ShoppingItem
from ..services.shopping import refresh_shopping_list
from .helpers import household_required
from .mealplan import _parse_date as parse_date
from .mealplan import week_start_for

bp = Blueprint("shopping", __name__)


@bp.route("/shopping-list")
@household_required
def show():
    requested = parse_date(request.args.get("week"))
    week_start = week_start_for(requested or date.today())
    week_end = week_start + timedelta(days=6)

    # Rebuild from the meal plan every time the page is opened, so the list is
    # always current. Items that were already checked stay checked.
    refresh_shopping_list(current_user.household_id, week_start)

    items = db.session.scalars(
        db.select(ShoppingItem).filter_by(
            household_id=current_user.household_id, week_start=week_start
        )
    ).all()
    items.sort(key=lambda i: (i.ingredient.name, i.unit))

    planned_count = db.session.scalar(
        db.select(db.func.count())
        .select_from(MealPlanEntry)
        .where(
            MealPlanEntry.household_id == current_user.household_id,
            MealPlanEntry.date >= week_start,
            MealPlanEntry.date <= week_end,
        )
    )

    return render_template(
        "shopping_list.html",
        to_buy=[i for i in items if not i.is_checked],
        in_cart=[i for i in items if i.is_checked],
        planned_count=planned_count,
        week_start=week_start,
        week_end=week_end,
        previous_week=(week_start - timedelta(days=7)).isoformat(),
        next_week=(week_start + timedelta(days=7)).isoformat(),
    )


@bp.route("/shopping-list/<int:item_id>/toggle", methods=["POST"])
@household_required
def toggle(item_id):
    item = db.session.execute(
        db.select(ShoppingItem).filter_by(id=item_id, household_id=current_user.household_id)
    ).scalar_one_or_none()
    if item is None:
        abort(404)

    item.is_checked = not item.is_checked
    db.session.commit()
    return redirect(url_for("shopping.show", week=item.week_start.isoformat()))
