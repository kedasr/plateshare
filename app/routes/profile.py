from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import DietaryRestriction

bp = Blueprint("profile", __name__)


@bp.route("/profile/restrictions", methods=["GET", "POST"])
@login_required
def restrictions():
    options = db.session.scalars(
        db.select(DietaryRestriction).order_by(DietaryRestriction.name)
    ).all()

    if request.method == "POST":
        selected_ids = set()
        for raw in request.form.getlist("restrictions"):
            try:
                selected_ids.add(int(raw))
            except ValueError:
                abort(400)

        chosen = []
        if selected_ids:
            chosen = db.session.scalars(
                db.select(DietaryRestriction).where(DietaryRestriction.id.in_(selected_ids))
            ).all()
            if len(chosen) != len(selected_ids):
                abort(400)

        user = current_user._get_current_object()
        user.restrictions = chosen
        db.session.commit()

        flash("Your dietary needs were saved.", "success")
        return redirect(url_for("profile.restrictions"))

    my_ids = [r.id for r in current_user.restrictions]
    return render_template("restrictions.html", options=options, my_ids=my_ids)
