from functools import wraps

from flask import flash, redirect, url_for
from flask_login import current_user, login_required


def household_required(view):
    """Require a logged-in user who belongs to a household.

    Later features (recipes, meal plan, shopping list) use this so every query
    can be scoped to current_user.household_id.
    """

    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user.household_id is None:
            flash("Create or join a household first.", "error")
            return redirect(url_for("households.show"))
        return view(*args, **kwargs)

    return login_required(wrapped)
