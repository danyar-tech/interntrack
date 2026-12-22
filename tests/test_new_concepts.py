"""Each new concept: attack with the defence OFF (works), then ON (blocked)."""
import io
import os

import pyotp

from conftest import Browser

EVIL = b"<script>alert('I run inside InternTrack')</script>"
PDF = b"%PDF-1.4 invented cv"


def forged_post(app, form):
    """Bob is logged in and another website sends a form without our token."""
    bob = Browser(app)
    bob.login("bob")
    return bob, bob.client.post("/applications/new", data=dict(form, company="HACKED"))


def test_csrf_off_attack_works(make_app, form):
    bob, response = forged_post(make_app("csrf"), form)
    assert response.status_code == 302
    assert "HACKED" in bob.get("/").text


def test_csrf_on_attack_blocked(make_app, form):
    bob, response = forged_post(make_app(), form)
    assert response.status_code == 400
    assert "HACKED" not in bob.get("/").text


def upload(app, form, content, name):
    bob = Browser(app)
    bob.login("bob")
    data = dict(form, cv=(io.BytesIO(content), name))
    return bob, bob.post("/applications/new", data, page="/applications/new")


def test_upload_off_attack_works(make_app, form):
    bob, _ = upload(make_app("upload"), form, EVIL, "cv.html")
    response = bob.get("/applications/4/cv")
    assert response.mimetype == "text/html"                       # browser runs it
    assert "attachment" not in response.headers["Content-Disposition"]


def test_upload_on_wrong_type_blocked(make_app, form):
    bob, response = upload(make_app(), form, EVIL, "cv.html")
    assert "Only .pdf files are allowed" in response.text
    assert bob.get("/applications/4/cv").status_code == 404


def test_upload_on_fake_pdf_blocked(make_app, form):
    _, response = upload(make_app(), form, EVIL, "cv.pdf")
    assert "not a real PDF" in response.text


def test_upload_on_too_big_blocked(make_app, form):
    _, response = upload(make_app(), form, PDF + b"x" * 3_000_000, "cv.pdf")
    assert response.status_code == 413


def test_upload_on_real_pdf_is_downloaded(make_app, form):
    app = make_app()
    bob, _ = upload(app, form, PDF, "../../my cv.pdf")
    response = bob.get("/applications/4/cv")
    assert response.data == PDF
    assert response.headers["Content-Disposition"].startswith("attachment")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    stored = os.listdir(app.config["UPLOAD_FOLDER"])
    assert len(stored) == 1 and "cv" not in stored[0]             # random name on disk


def test_totp_off_stolen_password_works(make_app):
    thief = Browser(make_app("totp"))
    assert "Zagros Software" in thief.login("alice").text


def test_totp_on_stolen_password_blocked(make_app):
    thief = Browser(make_app())
    assert "Enter your code" in thief.login("alice").text
    assert thief.get("/").status_code == 302                      # still not logged in


def test_totp_on_wrong_code_blocked(make_app):
    app = make_app()
    thief = Browser(app)
    thief.login("alice")
    good = [pyotp.TOTP(app.alice_key).now()]
    wrong = "000000" if "000000" not in good else "111111"
    assert "Wrong code" in thief.post("/login/code", {"code": wrong}, page="/login/code").text


def test_totp_on_owner_can_log_in(make_app):
    app = make_app()
    alice = Browser(app)
    alice.login("alice")
    code = pyotp.TOTP(app.alice_key).now()
    assert "Zagros Software" in alice.post("/login/code", {"code": code}, page="/login/code").text


def test_totp_on_too_many_wrong_codes(make_app):
    app = make_app()
    thief = Browser(app)
    thief.login("alice")
    good = [pyotp.TOTP(app.alice_key).now()]
    wrong = "000000" if "000000" not in good else "111111"
    for _ in range(4):
        thief.post("/login/code", {"code": wrong}, page="/login/code")
    response = thief.post("/login/code", {"code": wrong}, page="/login/code")
    assert "Too many wrong codes" in response.text
    assert thief.get("/login/code").headers["Location"].endswith("/login")
