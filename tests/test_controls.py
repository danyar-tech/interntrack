"""The controls from our weeks."""
import pytest

from conftest import Browser
from seed import PASSWORD


@pytest.fixture
def app(make_app):
    return make_app()


@pytest.fixture
def bob(app):
    browser = Browser(app)
    browser.login("bob")
    return browser


def test_sql_injection_login_fails(app):
    response = Browser(app).login("' OR 1=1 --", "x")
    assert "Wrong username or password" in response.text


@pytest.mark.parametrize("field,bad", [
    ("company", "<script>"), ("role", "x"), ("status", "Hired"),
    ("deadline", "tomorrow"), ("private_notes", "x" * 501)])
def test_bad_input_is_rejected(bob, app, query, form, field, bad):
    form[field] = bad
    bob.post("/applications/new", form, page="/applications/new")
    assert len(query(app, "SELECT * FROM applications")) == 3     # nothing added


def test_user_sees_only_own_data(bob):
    page = bob.get("/").text
    assert "Tigris Bank" in page and "Zagros Software" not in page


def test_user_cannot_touch_other_rows(bob, app, query, form):
    assert bob.get("/applications/1/edit").status_code == 404
    assert bob.get("/applications/1/cv").status_code == 404
    assert bob.post("/applications/1/edit", form, page="/").status_code == 404
    assert bob.post("/applications/1/delete", page="/").status_code == 404
    assert query(app, "SELECT company FROM applications WHERE id = 1")[0][0] == "Zagros Software"


def test_owner_can_edit_and_delete(bob, form):
    assert "Test Co" in bob.post("/applications/3/edit", form, page="/").text
    assert "Test Co" not in bob.post("/applications/3/delete", page="/").text


def test_register_then_login(app):
    new = Browser(app)
    new.post("/register", {"username": "sara", "password": "long-password-1"})
    assert "No applications yet" in new.login("sara", "long-password-1").text


def test_password_is_hashed(app, query):
    stored = query(app, "SELECT password_hash FROM users")[0][0]
    assert PASSWORD not in stored and stored.startswith("scrypt:")


def test_private_notes_are_encrypted(app, query):
    stored = query(app, "SELECT private_notes FROM applications")[0][0]
    assert "Salary" not in stored and stored.startswith("gAAAA")


def test_login_is_required(app):
    assert "/login" in Browser(app).get("/").headers["Location"]


def test_logout_ends_session(bob):
    bob.post("/logout", page="/")
    assert bob.get("/").status_code == 302


def test_session_cookie_flags(app):
    cookie = Browser(app).get("/login").headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_error_page_hides_details(app, caplog):
    @app.get("/boom")
    def boom():
        raise RuntimeError("secret detail")
    response = app.test_client().get("/boom")
    assert response.status_code == 500
    assert "Something went wrong" in response.text
    assert "secret detail" not in response.text and "Traceback" not in response.text
    assert "secret detail" not in caplog.text


def test_password_is_never_logged(app, caplog):
    Browser(app).login("bob", "my-typed-password")
    assert "login failed" in caplog.text
    assert "my-typed-password" not in caplog.text
