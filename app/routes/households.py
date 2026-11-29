from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Household, User

bp = Blueprint("households", __name__)


@bp.route("/household")
@login_required
def show():
    return render_template("household.html", household=current_user.household)


@bp.route("/household/create", methods=["GET", "POST"])
@login_required
def create():
    if current_user.household_id is not None:
        flash("You are already in a household.", "error")
        return redirect(url_for("households.show"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Give your household a name.", "error")
            return render_template("create_household.html"), 400
        if len(name) > 100:
            flash("Household names can be at most 100 characters.", "error")
            return render_template("create_household.html", name=name), 400

        household = Household(name=name)
        user = current_user._get_current_object()
        user.household = household
        db.session.add(household)
        db.session.commit()

        flash("Household created. Share the invite code with your roommates.", "success")
        return redirect(url_for("households.show"))

    return render_template("create_household.html")


@bp.route("/household/join", methods=["GET", "POST"])
@login_required
def join():
    if current_user.household_id is not None:
        flash("You are already in a household.", "error")
        return redirect(url_for("households.show"))

    if request.method == "POST":
        code = request.form.get("invite_code", "").strip().upper()
        household = db.session.execute(
            db.select(Household).filter_by(invite_code=code)
        ).scalar_one_or_none()

        if household is None:
            flash("That invite code was not found. Check it and try again.", "error")
            return render_template("join_household.html"), 400

        user = current_user._get_current_object()
        user.household = household
        db.session.commit()

        flash("You joined " + household.name + ".", "success")
        return redirect(url_for("households.show"))

    return render_template("join_household.html")


@bp.route("/household/leave", methods=["POST"])
@login_required
def leave():
    user = current_user._get_current_object()
    household_id = user.household_id
    if household_id is None:
        return redirect(url_for("households.show"))

    user.household_id = None
    db.session.flush()

    remaining = db.session.scalar(
        db.select(db.func.count()).select_from(User).where(User.household_id == household_id)
    )
    if remaining == 0:
        # Last member left: remove the empty household and its data
        household = db.session.get(Household, household_id)
        db.session.delete(household)

    db.session.commit()
    flash("You left the household.", "success")
    return redirect(url_for("households.show"))
