"""Клиент OMDb и Wikidata с готовыми ответами вместо интернета."""

import httpx
import pytest

from app.domain.exceptions import MovieAPIError, NotFoundError
from app.domain.movie import Movie
from app.external.movie_api import MovieAPIClient

ARRIVAL = {"Title": "Arrival", "Year": "2016", "imdbID": "tt2543164", "Type": "movie", "Poster": "https://x.com/a.jpg"}


def client_with(handler):
    return MovieAPIClient(httpx.Client(transport=httpx.MockTransport(handler)))


def test_latin_title_goes_straight_to_omdb():
    def handler(request):
        assert request.url.host == "www.omdbapi.com"
        assert request.url.params["s"] == "Arrival"
        return httpx.Response(200, json={"Search": [ARRIVAL], "Response": "True"})

    movie = client_with(handler).search("Arrival")[0]
    assert (movie.title, movie.year, movie.poster_url) == ("Arrival", 2016, "https://x.com/a.jpg")


def test_russian_title_goes_through_wikidata():
    def handler(request):
        params = request.url.params
        if params.get("action") == "query":
            assert params["srsearch"].startswith("Прибытие ")
            return httpx.Response(200, json={"query": {"search": [{"title": "Q1"}]}})
        if params.get("action") == "wbgetentities":
            claim = {"mainsnak": {"datavalue": {"value": "tt2543164"}}}
            return httpx.Response(200, json={"entities": {"Q1": {"claims": {"P345": [claim]}}}})
        assert params["i"] == "tt2543164"
        return httpx.Response(200, json=ARRIVAL)

    assert [movie.title for movie in client_with(handler).search("Прибытие")] == ["Arrival"]


def test_nothing_found_is_an_empty_list():
    client = client_with(lambda _: httpx.Response(200, json={"Response": "False", "Error": "Movie not found!"}))
    assert client.search("zzzz") == []
    with pytest.raises(NotFoundError):
        client.get("tt0000000")


def raise_timeout(_):
    raise httpx.ReadTimeout("slow")


@pytest.mark.parametrize("handler", [
    raise_timeout,
    lambda _: httpx.Response(500),
    lambda _: httpx.Response(401, json={"Error": "Invalid API key!"}),
    lambda _: httpx.Response(200, text="<html>"),
    lambda _: httpx.Response(200, json={"Search": [{"Title": "Без номера"}]}),
    lambda _: httpx.Response(200, json={"Response": "False", "Error": "Request limit reached!"}),
])
def test_every_failure_becomes_movie_api_error(handler):
    with pytest.raises(MovieAPIError):
        client_with(handler).search("Arrival")


@pytest.mark.parametrize("text, year", [("2016", 2016), ("2016–2018", 2016), ("", None), ("N/A", None)])
def test_year_is_converted_to_number(text, year):
    assert Movie.parse_year(text) == year


def test_unsafe_poster_address_is_dropped():
    assert Movie.from_omdb({**ARRIVAL, "Poster": "javascript:alert(1)"}).poster_url is None
