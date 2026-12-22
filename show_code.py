"""Demo helper: plays the role of alice's phone and prints her current code."""
import pyotp

from app import create_app
from db import get_db
from security import decrypt

with create_app().app_context():
    row = get_db().execute("SELECT totp_secret FROM users WHERE username = ?", ("alice",)).fetchone()
    print(pyotp.TOTP(decrypt(row["totp_secret"])).now() if row else "Run python seed.py first.")
