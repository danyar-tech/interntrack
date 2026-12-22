"""Validation, encryption and the safe-upload check."""
import os
import re
import uuid
from datetime import date

from cryptography.fernet import Fernet
from flask import current_app
from werkzeug.utils import secure_filename

STATUSES = ["Saved", "Applied", "Interview", "Offer", "Rejected"]


# ---------- Server-side allowlist validation ----------

def valid_username(text):
    return re.fullmatch(r"[a-z0-9_]{3,20}", text) is not None


def valid_password(text):
    return 10 <= len(text) <= 128


def check_application(form):
    """Return (clean data, list of errors)."""
    data = {
        "company": form.get("company", "").strip(),
        "role": form.get("role", "").strip(),
        "status": form.get("status", ""),
        "deadline": form.get("deadline", ""),
        "private_notes": form.get("private_notes", "").strip(),
    }
    errors = []
    for field in ("company", "role"):
        if not re.fullmatch(r"[\w &.,'()+/-]{2,60}", data[field]):
            errors.append(f"{field.capitalize()}: 2-60 letters, numbers or basic punctuation.")
    if data["status"] not in STATUSES:
        errors.append("Choose a status from the list.")
    try:
        date.fromisoformat(data["deadline"])
    except ValueError:
        errors.append("Enter a valid deadline date.")
    if len(data["private_notes"]) > 500:
        errors.append("Private notes: 500 characters at most.")
    return data, errors


# ---------- Encryption of private fields ----------

def encrypt(text):
    return Fernet(current_app.config["ENCRYPTION_KEY"]).encrypt(text.encode()).decode()


def decrypt(token):
    return Fernet(current_app.config["ENCRYPTION_KEY"]).decrypt(token.encode()).decode()


# ---------- New concept: safe file upload ----------

def save_cv(file):
    """Save an uploaded CV. Return (shown name, stored name, error)."""
    if current_app.config["DEFENCE_UPLOAD"]:
        shown_name = secure_filename(file.filename)
        if not shown_name.lower().endswith(".pdf"):
            return None, None, "Only .pdf files are allowed."
        first_bytes = file.stream.read(5)
        file.stream.seek(0)
        if first_bytes != b"%PDF-":
            return None, None, "This file is not a real PDF."
        stored_name = uuid.uuid4().hex + ".pdf"
    else:
        # DEFENCE OFF: any type is accepted and keeps its own extension
        shown_name = os.path.basename(file.filename)
        stored_name = uuid.uuid4().hex + os.path.splitext(shown_name)[1]
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], stored_name))
    return shown_name, stored_name, None


def delete_cv(stored_name):
    if stored_name:
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored_name)
        if os.path.exists(path):
            os.remove(path)
