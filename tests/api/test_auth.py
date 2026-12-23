"""Регистрация, вход, токены, лимит запросов и формат ошибок."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app import config
from tests.api.conftest import PASSWORD

ACCOUNT = {"display_name": "Аня", "email": "Anya@example.com", "password": PASSWORD}


def test_register_and_login(client):
    created = client.post("/api/v1/auth/register", json=ACCOUNT)
    assert created.status_code == 201
    assert created.json() == {"id": 1, "display_name": "Аня", "email": "anya@example.com"}  # без хеша пароля

    login = client.post("/api/v1/auth/login", json={"email": "anya@example.com", "password": PASSWORD})
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


def test_email_cannot_be_registered_twice(client):
    client.post("/api/v1/auth/register", json=ACCOUNT)
    assert client.post("/api/v1/auth/register", json=ACCOUNT).status_code == 409


@pytest.mark.parametrize("change", [{"password": "short"}, {"password": "я" * 40}, {"email": "нет"}, {"display_name": ""}])
def test_register_rejects_invalid_input(client, change):
    response = client.post("/api/v1/auth/register", json=ACCOUNT | change)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_data"


def test_wrong_password_and_unknown_email_look_the_same(client):
    client.post("/api/v1/auth/register", json=ACCOUNT)
    wrong = client.post("/api/v1/auth/login", json={"email": "anya@example.com", "password": "неверный"})
    unknown = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "неверный"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def token(user_id="1", minutes=5, secret=None):
    expires = datetime.now(UTC) + timedelta(minutes=minutes)
    return jwt.encode({"sub": user_id, "exp": expires}, secret or config.JWT_SECRET, "HS256")


@pytest.mark.parametrize("header", [
    {},
    {"Authorization": "Bearer мусор".encode()},
    {"Authorization": f"Bearer {token(minutes=-1)}"},
    {"Authorization": f"Bearer {token(secret='another-secret-that-is-long-enough!!')}"},
    {"Authorization": f"Bearer {token(user_id='999')}"},
], ids=["missing", "garbage", "expired", "forged", "deleted user"])
def test_bad_token_is_rejected(client, header):
    response = client.get("/api/v1/nights", headers=header)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_login_attempts_are_limited(client):
    body = {"email": "anya@example.com", "password": "неверный"}
    codes = [client.post("/api/v1/auth/login", json=body).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    blocked = client.post("/api/v1/auth/login", json=body)
    assert int(blocked.headers["Retry-After"]) > 0


def test_cors_allows_only_our_site(client):
    allowed = client.get("/api/v1/nights", headers={"Origin": "http://localhost:8000"})
    stranger = client.get("/api/v1/nights", headers={"Origin": "http://evil.example"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:8000"
    assert "access-control-allow-origin" not in stranger.headers


def test_internal_error_hides_details(client, anya, monkeypatch):
    def broken(*_, **__):
        raise RuntimeError("секретные подробности")

    monkeypatch.setattr("app.api.nights.NightRepository.list_for_user", broken)
    response = client.get("/api/v1/nights", headers=anya)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "секретные" not in response.text
