import uuid
from datetime import timedelta

from app.config import get_settings
from app.security import create_access_token

USER = {"email": "eesha@example.com", "password": "correct-horse-1", "name": "Eesha"}
COOKIE = get_settings().session_cookie_name


async def signup_and_login(client):
    await client.post("/auth/signup", json=USER)
    return await client.post(
        "/auth/login", json={"email": USER["email"], "password": USER["password"]}
    )


async def test_login_sets_an_httponly_session_cookie(client):
    response = await signup_and_login(client)

    assert response.status_code == 200
    set_cookie = response.headers["set-cookie"]
    assert f"{COOKIE}=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "samesite=lax" in set_cookie.lower()


async def test_wrong_password_and_unknown_email_get_the_same_error(client):
    await client.post("/auth/signup", json=USER)

    wrong_password = await client.post(
        "/auth/login", json={"email": USER["email"], "password": "wrong-password"}
    )
    unknown_email = await client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": "wrong-password"}
    )

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


async def test_me_returns_the_logged_in_user(client):
    await signup_and_login(client)

    response = await client.get("/auth/me")

    assert response.status_code == 200
    assert response.json()["email"] == USER["email"]


async def test_me_without_a_cookie_is_rejected(client):
    response = await client.get("/auth/me")

    assert response.status_code == 401


async def test_tampered_token_is_rejected(client):
    await signup_and_login(client)
    header, payload, signature = client.cookies[COOKIE].split(".")
    forged_signature = ("A" if signature[0] != "A" else "B") + signature[1:]
    client.cookies.set(COOKIE, f"{header}.{payload}.{forged_signature}")

    response = await client.get("/auth/me")

    assert response.status_code == 401


async def test_expired_token_is_rejected(client):
    login = await signup_and_login(client)
    user_id = uuid.UUID(login.json()["id"])
    client.cookies.set(COOKIE, create_access_token(user_id, expires_in=timedelta(seconds=-1)))

    response = await client.get("/auth/me")

    assert response.status_code == 401


async def test_logout_clears_the_session(client):
    await signup_and_login(client)

    logout = await client.post("/auth/logout")
    after = await client.get("/auth/me")

    assert logout.status_code == 204
    assert after.status_code == 401


async def test_remember_me_keeps_you_signed_in_for_30_days(client):
    await client.post("/auth/signup", json=USER)
    response = await client.post(
        "/auth/login",
        json={"email": USER["email"], "password": USER["password"], "remember": True},
    )

    assert f"Max-Age={30 * 24 * 60 * 60}" in response.headers["set-cookie"]


async def test_without_remember_me_the_cookie_ends_with_the_browser(client):
    response = await signup_and_login(client)

    set_cookie = response.headers["set-cookie"]
    assert "Max-Age" not in set_cookie
    assert "expires" not in set_cookie.lower()
