"""CRUD киновечеров, поиск, фильтры, страницы и права доступа."""

import pytest

from tests.api.conftest import DATE

URL = "/api/v1/nights"


def test_create_and_read_night(client, anya):
    created = client.post(URL, json={"title": "Фантастика", "date": DATE}, headers=anya)
    assert created.status_code == 201
    night = client.get(created.headers["Location"], headers=anya).json()
    assert night == created.json()
    assert (night["role"], night["status"], len(night["invite_code"])) == ("organizer", "nominating", 6)


@pytest.mark.parametrize("change", [{"title": ""}, {"title": "  "}, {"date": "2020-01-01T20:00"}, {"date": "завтра"}])
def test_create_rejects_invalid_input(client, anya, change):
    assert client.post(URL, json={"title": "Фантастика", "date": DATE} | change, headers=anya).status_code == 422


def test_organizer_updates_and_deletes_night(client, anya, night, films):
    url = f"{URL}/{night['id']}"
    updated = client.put(url, json={"title": "Комедии", "date": DATE}, headers=anya)
    assert updated.json()["title"] == "Комедии"
    client.patch(f"{url}/status", json={"status": "voting"}, headers=anya)
    client.post(f"{url}/votes", json={"nomination_id": films[0]}, headers=anya)
    client.patch(f"{url}/status", json={"status": "closed"}, headers=anya)  # у вечера есть победитель
    assert client.delete(url, headers=anya).status_code == 204
    assert client.get(url, headers=anya).status_code == 404


def test_participant_cannot_manage_night(client, borya, night, films):
    url = f"{URL}/{night['id']}"
    responses = [
        client.put(url, json={"title": "Моё", "date": DATE}, headers=borya),
        client.delete(url, headers=borya),
        client.patch(f"{url}/status", json={"status": "voting"}, headers=borya),
        client.patch(f"{url}/winner", json={"nomination_id": films[0]}, headers=borya),
        client.delete(f"/api/v1/nominations/{films[0]}", headers=borya),
    ]
    assert [response.status_code for response in responses] == [403] * 5


def test_stranger_sees_nothing(client, sign_in, night, films):
    stranger = sign_in("stranger")
    url = f"{URL}/{night['id']}"
    for path in ("", "/members", "/nominations", "/results"):
        assert client.get(url + path, headers=stranger).status_code == 403
    assert client.post(f"{url}/votes", json={"nomination_id": films[0]}, headers=stranger).status_code == 403
    assert client.get(URL, headers=stranger).json()["total"] == 0


def test_join_by_code(client, sign_in, night):
    vera = sign_in("vera")
    joined = client.post(f"{URL}/join", json={"invite_code": night["invite_code"].lower()}, headers=vera)
    assert joined.json()["role"] == "participant"
    assert client.post(f"{URL}/join", json={"invite_code": night["invite_code"]}, headers=vera).status_code == 409
    assert client.post(f"{URL}/join", json={"invite_code": "НЕТ"}, headers=vera).status_code == 404
    members = client.get(f"{URL}/{night['id']}/members", headers=vera).json()
    assert [(member["display_name"], member["role"]) for member in members] == [
        ("anya", "organizer"), ("borya", "participant"), ("vera", "participant"),
    ]


def test_search_filter_sort_and_pages(client, anya, borya, night):
    for number, title in enumerate(["Комедии", "Аниме", "Ужасы 100%"], start=1):
        client.post(URL, json={"title": title, "date": f"2090-0{number}-01T20:00"}, headers=anya)

    def titles(user=anya, **params):
        return [item["title"] for item in client.get(URL, params=params, headers=user).json()["items"]]

    assert titles() == ["Комедии", "Аниме", "Ужасы 100%", "Фантастика"]
    assert titles(sort="-date")[0] == "Фантастика"
    assert titles(sort="title") == ["Аниме", "Комедии", "Ужасы 100%", "Фантастика"]
    assert titles(q="КОМ") == ["Комедии"]  # кириллица без учёта регистра
    assert titles(q="%") == ["Ужасы 100%"]  # символы LIKE ищутся как обычный текст
    assert titles(q="' OR 1=1 --") == []
    assert titles(status="voting") == []
    assert titles(user=borya, role="organizer") == []
    assert titles(user=borya, role="participant") == ["Фантастика"]

    second = client.get(URL, params={"page": 2, "page_size": 3}, headers=anya).json()
    assert (second["total"], second["pages"], len(second["items"])) == (4, 2, 1)
    assert client.get(URL, params={"page": 0}, headers=anya).status_code == 422


@pytest.mark.parametrize("night_id, status", [("999", 404), ("abc", 422), ("99999999999999999999", 422)])
def test_wrong_night_id(client, anya, night_id, status):
    response = client.get(f"{URL}/{night_id}", headers=anya)
    assert response.status_code == status
    assert set(response.json()["error"]) == {"code", "message"}
