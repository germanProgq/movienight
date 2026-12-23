"""Поиск фильмов в OMDb. Русские названия сначала ищутся в Wikidata."""

import logging
import re
import time

import httpx

from app import config
from app.domain.exceptions import MovieAPIError, NotFoundError
from app.domain.movie import Movie

logger = logging.getLogger(__name__)


class MovieAPIClient:
    """Отправляет HTTP-запросы и превращает JSON-ответы в объекты Movie."""

    OMDB_URL = "https://www.omdbapi.com/"
    WIKIDATA_URL = "https://www.wikidata.org/w/api.php"
    TIMEOUT_SECONDS = 6
    MAX_RUSSIAN_RESULTS = 5
    # Типы объектов Wikidata: фильм, аниме, полнометражный мультфильм, короткометражка
    FILM_TYPES = ("Q11424", "Q20650540", "Q29168811", "Q24862")

    def __init__(self, http=None):
        # В тестах сюда передаётся клиент с готовыми ответами вместо интернета
        self._http = http or httpx.Client(
            timeout=self.TIMEOUT_SECONDS,
            headers={"User-Agent": "MovieNight/1.0 (student project)"},
        )

    def search(self, title):
        """Возвращает список фильмов. Способ поиска зависит от алфавита."""
        try:
            if self.has_cyrillic(title):
                return self._search_russian(title)
            data = self._omdb({"s": title, "type": "movie"})
            return [Movie.from_omdb(item) for item in data.get("Search", [])]
        except (KeyError, TypeError):
            raise MovieAPIError("Сервис фильмов прислал непонятный ответ. Повторите поиск.")

    def get(self, imdb_id):
        """Загружает один фильм по идентификатору IMDb."""
        data = self._omdb({"i": imdb_id})
        if data.get("Type") != "movie":
            raise NotFoundError("Фильм не найден.")
        return Movie.from_omdb(data)

    @staticmethod
    def has_cyrillic(text):
        return re.search("[а-яё]", text.lower()) is not None

    def _search_russian(self, title):
        """Wikidata находит фильм по русскому названию, OMDb даёт год и постер."""
        movies = []
        for imdb_id in self._find_imdb_ids(title):
            try:
                movies.append(self.get(imdb_id))
            except NotFoundError:
                continue  # фильма нет в OMDb, показываем остальные
        return movies

    def _find_imdb_ids(self, title):
        film_types = "|".join(f"P31={film_type}" for film_type in self.FILM_TYPES)
        found = self._request(self.WIKIDATA_URL, {
            "action": "query",
            "list": "search",
            "srsearch": f"{title} haswbstatement:{film_types} haswbstatement:P345",
            "srlimit": self.MAX_RUSSIAN_RESULTS,
            "format": "json",
        })
        item_ids = [item["title"] for item in found.get("query", {}).get("search", [])]
        if not item_ids:
            return []

        details = self._request(self.WIKIDATA_URL, {
            "action": "wbgetentities",
            "ids": "|".join(item_ids),
            "props": "claims",
            "format": "json",
        })
        # P345 — свойство «идентификатор IMDb»
        claims = [details["entities"][item_id]["claims"]["P345"][0] for item_id in item_ids]
        return [claim["mainsnak"]["datavalue"]["value"] for claim in claims]

    def _omdb(self, params):
        data = self._request(self.OMDB_URL, {**params, "apikey": config.OMDB_API_KEY})
        # OMDb отвечает кодом 200 и на неудачный поиск, причина лежит в поле Error
        if data.get("Response") == "False" and "limit" in data.get("Error", "").lower():
            raise MovieAPIError("Дневной лимит поиска исчерпан. Попробуйте завтра.")
        return data

    def _request(self, url, params):
        """Один HTTP-запрос. Любой сбой превращается в понятную ошибку."""
        started = time.monotonic()
        try:
            response = self._http.get(url, params=params)
            response.raise_for_status()
            return response.json()
        except httpx.TimeoutException:
            raise MovieAPIError("Сервис фильмов не ответил вовремя. Повторите поиск.")
        except (httpx.HTTPError, ValueError) as error:
            # Текст ошибки не пишем: в адресе запроса есть ключ API
            logger.warning("Ошибка сервиса фильмов: %s", type(error).__name__)
            raise MovieAPIError("Сервис фильмов сейчас недоступен. Повторите поиск позже.")
        finally:
            logger.info("%s ответил за %.2f с", httpx.URL(url).host, time.monotonic() - started)


def get_movie_api():
    """Один клиент на всё приложение. В тестах заменяется на поддельный."""
    return movie_api


movie_api = MovieAPIClient()
