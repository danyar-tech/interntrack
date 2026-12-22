"""Register, login, two-factor login (TOTP) and logout."""
from functools import wraps

import pyotp
import segno
from flask import (Blueprint, current_app, flash, g, redirect,
                   render_template, request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db
from security import decrypt, encrypt, valid_password, valid_username

bp = Blueprint("auth", __name__)
MAX_CODE_TRIES = 5


@bp.before_app_request
def load_user():
    g.user = None
    if "user_id" in session:
        g.user = get_db().execute(
            "SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def start_session(user):
    session.clear()              # drop everything from before the login
    session.permanent = True     # expires after PERMANENT_SESSION_LIFETIME
    session["user_id"] = user["id"]
    current_app.logger.info("login ok user_id=%s", user["id"])


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        if not valid_username(username):
            flash("Username: 3-20 letters, numbers or _.")
        elif not valid_password(password):
            flash("Password: 10-128 characters.")
        elif db.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            flash("That username is taken.")
        else:
            db.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)",
                       (username, generate_password_hash(password)))
            db.commit()
            flash("Account created. Log in to continue.")
            return redirect(url_for("auth.login"))
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            current_app.logger.warning("login failed ip=%s", request.remote_addr)
            flash("Wrong username or password.")
        elif user["totp_enabled"] and current_app.config["DEFENCE_TOTP"]:
            # Password is right, but the user is NOT logged in yet
            session.clear()
            session["pending_user_id"] = user["id"]
            return redirect(url_for("auth.login_code"))
        else:
            start_session(user)
            return redirect(url_for("applications.index"))
    return render_template("login.html")


# ---------- New concept: two-factor login with TOTP ----------

def code_is_valid(user, code):
    secret = decrypt(user["totp_secret"])
    # valid_window=1 also accepts the code just before and after (clock drift)
    return pyotp.TOTP(secret).verify(code, valid_window=1)


@bp.route("/login/code", methods=["GET", "POST"])
def login_code():
    if "pending_user_id" not in session:
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        user = get_db().execute("SELECT * FROM users WHERE id = ?",
                                (session["pending_user_id"],)).fetchone()
        if user and code_is_valid(user, request.form.get("code", "").strip()):
            start_session(user)
            return redirect(url_for("applications.index"))
        current_app.logger.warning("2fa failed user_id=%s", session["pending_user_id"])
        # Fix: at most 5 wrong codes, then the password must be entered again
        session["code_tries"] = session.get("code_tries", 0) + 1
        if session["code_tries"] >= MAX_CODE_TRIES:
            session.clear()
            flash("Too many wrong codes. Log in again.")
            return redirect(url_for("auth.login"))
        flash("Wrong code.")
    return render_template("login_code.html")


@bp.route("/2fa/setup", methods=["GET", "POST"])
@login_required
def setup_2fa():
    if g.user["totp_enabled"]:
        return render_template("setup_2fa.html", enabled=True)
    db = get_db()
    if request.method == "POST":
        if g.user["totp_secret"] and code_is_valid(g.user, request.form.get("code", "").strip()):
            db.execute("UPDATE users SET totp_enabled = 1 WHERE id = ?", (g.user["id"],))
            db.commit()
            current_app.logger.info("2fa enabled user_id=%s", g.user["id"])
            flash("Two-factor login is on.")
            return redirect(url_for("applications.index"))
        flash("Wrong code. Scan the new QR code and try again.")
    secret = pyotp.random_base32()
    db.execute("UPDATE users SET totp_secret = ? WHERE id = ?", (encrypt(secret), g.user["id"]))
    db.commit()
    uri = pyotp.TOTP(secret).provisioning_uri(g.user["username"], issuer_name="InternTrack")
    qr = segno.make(uri).svg_data_uri(scale=5)
    return render_template("setup_2fa.html", enabled=False, secret=secret, qr=qr)


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
