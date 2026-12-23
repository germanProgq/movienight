"""Общая подготовка API-тестов: отдельная база и поддельный поиск фильмов."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main
from app.db.database import engine
from app.domain.exceptions import NotFoundError
from app.domain.movie import Movie
from app.external.movie_api import get_movie_api

PASSWORD = "kinovecher-2026"
DATE = "2090-12-25T20:00:00"


class FakeMovieAPI:
    """Отвечает как MovieAPIClient, но без интернета."""

    movies = {
        "tt2543164": Movie("tt2543164", "Arrival", 2016),
        "tt0245429": Movie("tt0245429", "Spirited Away", 2001),
        "tt0078748": Movie("tt0078748", "Alien", 1979),
    }

    def search(self, title):
        return [movie for movie in self.movies.values() if title.lower() in movie.title.lower()]

    def get(self, imdb_id):
        if imdb_id not in self.movies:
            raise NotFoundError("Фильм не найден.")
        found = self.movies[imdb_id]
        return Movie(found.imdb_id, found.title, found.year)


@pytest.fixture
def client(monkeypatch):
    engine.dispose()
    Path(engine.url.database).unlink(missing_ok=True)  # каждый тест начинает с пустой базы
    main.all_requests._requests.clear()
    main.login_requests._requests.clear()
    main.search_requests._requests.clear()
    monkeypatch.setitem(main.app.dependency_overrides, get_movie_api, FakeMovieAPI)
    with TestClient(main.app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def sign_in(client):
    """Функция: регистрирует пользователя и возвращает его заголовки."""

    def register_and_login(name):
        email = f"{name}@example.com"
        client.post("/api/v1/auth/register", json={"display_name": name, "email": email, "password": PASSWORD})
        token = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return register_and_login


@pytest.fixture
def anya(sign_in):
    return sign_in("anya")


@pytest.fixture
def borya(sign_in):
    return sign_in("borya")


@pytest.fixture
def night(client, anya, borya):
    """Вечер, который организовала Аня, а Боря присоединился."""
    created = client.post("/api/v1/nights", json={"title": "Фантастика", "date": DATE}, headers=anya).json()
    client.post("/api/v1/nights/join", json={"invite_code": created["invite_code"]}, headers=borya)
    return created


@pytest.fixture
def films(client, night, anya):
    """Два фильма в списке вечера. Возвращает id номинаций."""
    url = f"/api/v1/nights/{night['id']}/nominations"
    return [client.post(url, json={"imdb_id": imdb_id}, headers=anya).json()["id"] for imdb_id in ("tt2543164", "tt0245429")]
