"""Reset the two test accounts (invented data) and print alice's 2FA key."""
import pyotp
from werkzeug.security import generate_password_hash

from app import create_app
from db import get_db
from security import encrypt

PASSWORD = "Internship-2026"
ROWS = {
    "alice": [("Zagros Software", "Security Intern", "Interview", "2027-01-15",
               "Salary 450 USD. Recruiter: Sara, very friendly."),
              ("Erbil Cloud", "DevOps Intern", "Applied", "2027-02-01",
               "Salary 400 USD. Ask about remote days.")],
    "bob": [("Tigris Bank", "SOC Intern", "Saved", "2027-01-20",
             "Salary 500 USD. Needs two references.")],
}


def seed():
    db = get_db()
    secret = pyotp.random_base32()
    for name, rows in ROWS.items():
        db.execute("DELETE FROM applications WHERE user_id IN"
                   " (SELECT id FROM users WHERE username = ?)", (name,))
        db.execute("DELETE FROM users WHERE username = ?", (name,))
        user_id = db.execute(
            "INSERT INTO users (username, password_hash, totp_secret, totp_enabled)"
            " VALUES (?, ?, ?, ?)",
            (name, generate_password_hash(PASSWORD),
             encrypt(secret) if name == "alice" else None, int(name == "alice"))).lastrowid
        for company, role, status, deadline, notes in rows:
            db.execute("INSERT INTO applications (user_id, company, role, status, deadline,"
                       " private_notes) VALUES (?, ?, ?, ?, ?, ?)",
                       (user_id, company, role, status, deadline, encrypt(notes)))
    db.commit()
    return secret


if __name__ == "__main__":
    with create_app().app_context():
        key = seed()
    print("Test accounts (password for both: %s)" % PASSWORD)
    print("  bob    no two-factor login")
    print("  alice  two-factor login ON, authenticator key: %s" % key)
    print("No phone? Run: python show_code.py")
