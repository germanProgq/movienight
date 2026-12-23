"""Фильм и его номинация на киновечер."""

from app.domain.exceptions import InvalidDataError


class Movie:
    """Фильм, найденный во внешнем API."""

    def __init__(self, imdb_id, title, year=None, poster_url=None, id=None):
        if not imdb_id.startswith("tt"):
            raise InvalidDataError("Идентификатор фильма должен начинаться с «tt».")
        self.id = id
        self.imdb_id = imdb_id
        self.title = title
        self.year = year
        self.poster_url = poster_url

    @classmethod
    def from_omdb(cls, data):
        """Создаёт фильм из JSON-ответа OMDb."""
        poster = data.get("Poster", "")
        return cls(
            imdb_id=data["imdbID"],
            title=data["Title"],
            year=cls.parse_year(data.get("Year", "")),
            poster_url=poster if poster.startswith("https://") else None,
        )

    @staticmethod
    def parse_year(text):
        """Превращает строку «2016» или «2016–2018» в число. Если года нет, вернёт None."""
        try:
            return int(text[:4])
        except ValueError:
            return None


class Nomination:
    """Связывает фильм с участником, который его предложил."""

    def __init__(self, movie, member_id, id=None):
        self.id = id
        self.movie = movie
        self.member_id = member_id
