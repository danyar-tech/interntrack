"""List, add, edit and delete internship applications, and open a CV."""
from flask import (Blueprint, abort, current_app, flash, g, redirect,
                   render_template, request, send_from_directory, url_for)

from auth import login_required
from db import get_db
from security import STATUSES, check_application, decrypt, delete_cv, encrypt, save_cv

bp = Blueprint("applications", __name__)


def get_own_application(app_id):
    """Find the row only if it belongs to the logged-in user, else 404."""
    row = get_db().execute(
        "SELECT * FROM applications WHERE id = ? AND user_id = ?",
        (app_id, g.user["id"])).fetchone()
    if row is None:
        abort(404)
    return row


@bp.get("/")
@login_required
def index():
    rows = get_db().execute(
        "SELECT * FROM applications WHERE user_id = ? ORDER BY deadline",
        (g.user["id"],)).fetchall()
    items = [dict(row, private_notes=decrypt(row["private_notes"])) for row in rows]
    return render_template("index.html", items=items)


@bp.route("/applications/new", methods=["GET", "POST"])
@login_required
def new():
    data = {}
    if request.method == "POST":
        data, errors = check_application(request.form)
        cv_name = cv_stored = None
        file = request.files.get("cv")
        if not errors and file and file.filename:
            cv_name, cv_stored, error = save_cv(file)
            if error:
                current_app.logger.warning("upload blocked user_id=%s", g.user["id"])
                errors.append(error)
        if not errors:
            db = get_db()
            db.execute(
                "INSERT INTO applications (user_id, company, role, status, deadline,"
                " private_notes, cv_name, cv_stored) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (g.user["id"], data["company"], data["role"], data["status"],
                 data["deadline"], encrypt(data["private_notes"]), cv_name, cv_stored))
            db.commit()
            return redirect(url_for("applications.index"))
        for error in errors:
            flash(error)
    return render_template("form.html", title="Add application", data=data,
                           statuses=STATUSES, show_upload=True)


@bp.route("/applications/<int:app_id>/edit", methods=["GET", "POST"])
@login_required
def edit(app_id):
    row = get_own_application(app_id)
    data = dict(row, private_notes=decrypt(row["private_notes"]))
    if request.method == "POST":
        data, errors = check_application(request.form)
        if not errors:
            db = get_db()
            db.execute(
                "UPDATE applications SET company = ?, role = ?, status = ?, deadline = ?,"
                " private_notes = ? WHERE id = ? AND user_id = ?",
                (data["company"], data["role"], data["status"], data["deadline"],
                 encrypt(data["private_notes"]), app_id, g.user["id"]))
            db.commit()
            return redirect(url_for("applications.index"))
        for error in errors:
            flash(error)
    return render_template("form.html", title="Edit application", data=data,
                           statuses=STATUSES, show_upload=False)


@bp.post("/applications/<int:app_id>/delete")
@login_required
def delete(app_id):
    row = get_own_application(app_id)
    db = get_db()
    db.execute("DELETE FROM applications WHERE id = ? AND user_id = ?", (app_id, g.user["id"]))
    db.commit()
    delete_cv(row["cv_stored"])
    current_app.logger.info("application deleted id=%s user_id=%s", app_id, g.user["id"])
    return redirect(url_for("applications.index"))


@bp.get("/applications/<int:app_id>/cv")
@login_required
def open_cv(app_id):
    row = get_own_application(app_id)
    if not row["cv_stored"]:
        abort(404)
    safe = current_app.config["DEFENCE_UPLOAD"]
    # Defence ON: the browser downloads the file. OFF: the browser runs it as a page.
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], row["cv_stored"],
                                   as_attachment=safe, download_name=row["cv_name"])
    if safe:
        response.headers["X-Content-Type-Options"] = "nosniff"
    return response
