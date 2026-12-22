"""InternTrack: start here.

python app.py                  all defences ON (normal use)
python app.py --off csrf       switch ONE defence off for the demo
python app.py --off upload
python app.py --off totp
"""
import argparse
import logging
import os
from datetime import timedelta

from dotenv import load_dotenv
from flask import Flask, render_template
from flask_wtf.csrf import CSRFProtect
from werkzeug.exceptions import HTTPException

import applications
import auth
from db import close_db, init_db

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_UPLOAD = 2 * 1024 * 1024   # 2 MB


def create_app(off=(), **settings):
    load_dotenv(os.path.join(HERE, ".env"))
    app = Flask(__name__)
    data_dir = os.environ.get("DATA_DIR", HERE)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        ENCRYPTION_KEY=os.environ.get("ENCRYPTION_KEY"),
        DATABASE=os.path.join(data_dir, "interntrack.db"),
        UPLOAD_FOLDER=os.path.join(data_dir, "uploads"),
        SESSION_COOKIE_HTTPONLY=True,       # JavaScript cannot read the cookie
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        DEFENCE_CSRF="csrf" not in off,
        DEFENCE_UPLOAD="upload" not in off,
        DEFENCE_TOTP="totp" not in off,
    )
    app.config.update(settings)
    if not app.config["SECRET_KEY"] or not app.config["ENCRYPTION_KEY"]:
        raise SystemExit("SECRET_KEY or ENCRYPTION_KEY is missing. See README.md, step 3.")

    # New concept: CSRF protection on every form
    app.config["WTF_CSRF_ENABLED"] = app.config["DEFENCE_CSRF"]
    CSRFProtect(app)

    # Part of safe upload: size limit
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD if app.config["DEFENCE_UPLOAD"] else None

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    app.logger.setLevel(logging.INFO)
    app.teardown_appcontext(close_db)
    app.register_blueprint(auth.bp)
    app.register_blueprint(applications.bp)
    with app.app_context():
        init_db()

    @app.errorhandler(Exception)
    def show_error(error):
        """One error page. Details go to the log, never to the user."""
        code = error.code if isinstance(error, HTTPException) else 500
        if code == 500:
            app.logger.error("unexpected error: %s", type(error).__name__)
        return render_template("error.html", code=code), code

    @app.context_processor
    def defence_banner():
        names = ("CSRF", "UPLOAD", "TOTP")
        return {"defences_off": [n for n in names if not app.config["DEFENCE_" + n]]}

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--off", action="append", default=[], choices=["csrf", "upload", "totp"])
    off = parser.parse_args().off
    # With a defence off, the app only listens on this computer
    host = "127.0.0.1" if off else os.environ.get("HOST", "127.0.0.1")
    create_app(off).run(host=host, port=5000, debug=False)
