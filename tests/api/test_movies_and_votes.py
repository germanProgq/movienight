"""Поиск фильмов, список, голосование и результаты."""

from sqlalchemy import create_engine, text

from app import config
from app.db.database import SessionLocal
from app.db.repositories import MovieRepository
from app.domain.exceptions import MovieAPIError
from app.domain.movie import Movie
from tests.api.conftest import FakeMovieAPI


def test_search_movies(client, anya):
    found = client.get("/api/v1/movies/search", params={"q": "arr"}, headers=anya)
    assert [movie["title"] for movie in found.json()] == ["Arrival"]
    assert client.get("/api/v1/movies/search", params={"q": "a"}, headers=anya).status_code == 422


def test_search_has_its_own_limit(client, anya):
    codes = [client.get("/api/v1/movies/search", params={"q": "Alien"}, headers=anya).status_code for _ in range(21)]
    assert codes == [200] * 20 + [429]
    assert client.get("/api/v1/nights", headers=anya).status_code == 200


def test_saved_films_work_without_movie_api(client, anya, borya, night, films, monkeypatch):
    def unavailable(*_):
        raise MovieAPIError("Сервис фильмов не ответил вовремя. Повторите поиск.")

    monkeypatch.setattr(FakeMovieAPI, "search", unavailable)
    url = f"/api/v1/nights/{night['id']}"
    assert client.get("/api/v1/movies/search", params={"q": "Arrival"}, headers=anya).status_code == 503
    client.patch(f"{url}/status", json={"status": "voting"}, headers=anya)
    assert client.post(f"{url}/votes", json={"nomination_id": films[0]}, headers=borya).status_code == 201


def test_nominate_list_and_remove(client, anya, borya, night):
    url = f"/api/v1/nights/{night['id']}/nominations"
    added = client.post(url, json={"imdb_id": "tt0078748"}, headers=borya)
    assert added.status_code == 201
    assert added.json()["nominated_by"] == "borya"
    assert client.post(url, json={"imdb_id": "tt0078748"}, headers=anya).status_code == 409
    assert client.post(url, json={"imdb_id": "tt9999999"}, headers=anya).status_code == 404
    assert client.post(url, json={"imdb_id": "Alien"}, headers=anya).status_code == 422
    assert client.get(url, headers=anya).json() == [added.json()]
    assert client.delete(f"/api/v1/nominations/{added.json()['id']}", headers=anya).status_code == 204
    assert client.get(url, headers=anya).json() == []
    assert client.delete("/api/v1/nominations/999", headers=anya).status_code == 404


def test_vote_change_withdraw(client, anya, borya, night, films):
    url = f"/api/v1/nights/{night['id']}"
    assert client.post(f"{url}/votes", json={"nomination_id": films[0]}, headers=borya).status_code == 409
    client.patch(f"{url}/status", json={"status": "voting"}, headers=anya)

    assert client.put(f"{url}/votes/me", json={"nomination_id": films[0]}, headers=borya).status_code == 404
    assert client.post(f"{url}/votes", json={"nomination_id": films[0]}, headers=borya).status_code == 201
    assert client.post(f"{url}/votes", json={"nomination_id": films[1]}, headers=borya).status_code == 409
    assert client.put(f"{url}/votes/me", json={"nomination_id": films[1]}, headers=borya).status_code == 200
    assert client.get(url, headers=borya).json()["my_vote"] == films[1]
    assert client.delete(f"{url}/votes/me", headers=borya).status_code == 204
    assert client.get(url, headers=borya).json()["votes_count"] == 0


def test_tie_is_settled_by_organizer(client, anya, borya, night, films):
    url = f"/api/v1/nights/{night['id']}"
    client.patch(f"{url}/status", json={"status": "voting"}, headers=anya)
    client.post(f"{url}/votes", json={"nomination_id": films[0]}, headers=anya)
    client.post(f"{url}/votes", json={"nomination_id": films[1]}, headers=borya)
    assert client.get(f"{url}/results", headers=anya).status_code == 409  # результаты ещё скрыты

    client.patch(f"{url}/status", json={"status": "closed"}, headers=anya)
    assert client.get(f"{url}/results", headers=borya).json()["outcome"] == "tie"

    settled = client.patch(f"{url}/winner", json={"nomination_id": films[1]}, headers=anya).json()
    assert (settled["outcome"], settled["winner_id"]) == ("winner", films[1])
    assert [film["votes"] for film in settled["films"]] == [1, 1]
    assert client.get(url, headers=borya).json()["winner"]["title"] == "Spirited Away"


def test_vote_for_film_from_another_night(client, anya, night, films):
    other = client.post("/api/v1/nights", json={"title": "Другой", "date": night["date"]}, headers=anya).json()
    url = f"/api/v1/nights/{other['id']}"
    for imdb_id in ("tt2543164", "tt0078748"):
        client.post(f"{url}/nominations", json={"imdb_id": imdb_id}, headers=anya)
    client.patch(f"{url}/status", json={"status": "voting"}, headers=anya)
    assert client.post(f"{url}/votes", json={"nomination_id": films[0]}, headers=anya).status_code == 404


def test_data_is_saved_to_disk(client, night, films):
    """Новое подключение, как после перезапуска, видит те же данные."""
    with create_engine(config.DATABASE_URL).connect() as connection:
        assert connection.scalar(text("SELECT title FROM movie_nights")) == "Фантастика"
        assert connection.scalar(text("SELECT count(*) FROM nominations")) == 2


def test_swagger_describes_every_operation(client):
    schema = client.get("/openapi.json").json()
    operations = [operation for path in schema["paths"].values() for operation in path.values()]
    assert len(operations) == 19
    assert all(operation["description"] for operation in operations)


def test_same_film_saved_twice_is_one_record(client):
    """Двое могут предложить новый фильм одновременно."""
    with SessionLocal() as db:
        movies = MovieRepository(db)
        first = movies.add(Movie("tt0078748", "Alien", 1979))
        second = movies.add(Movie("tt0078748", "Alien", 1979))
    assert first.id == second.id
