"""Поиск фильмов и список фильмов вечера."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.errors import describe_errors
from app.api.schemas import MovieResponse, NominationRequest, NominationResponse, RowId
from app.api.serializers import movie_json, nomination_json
from app.auth.dependencies import CurrentUser, Database
from app.db.repositories import MovieRepository, NightRepository
from app.external.movie_api import MovieAPIClient, get_movie_api

router = APIRouter(tags=["Фильмы"])

MovieAPI = Annotated[MovieAPIClient, Depends(get_movie_api)]


@router.get("/movies/search", response_model=list[MovieResponse], responses=describe_errors(401, 503))
def search_movies(
    q: Annotated[str, Query(min_length=2, max_length=100, description="Название на русском или английском")],
    user: CurrentUser,
    movie_api: MovieAPI,
):
    """Найти фильмы по названию через OMDb и Wikidata."""
    return [movie_json(movie) for movie in movie_api.search(q.strip())]


@router.post(
    "/nights/{night_id}/nominations",
    status_code=201,
    response_model=NominationResponse,
    responses=describe_errors(401, 403, 404, 409, 503),
)
def nominate_movie(night_id: RowId, body: NominationRequest, user: CurrentUser, db: Database, movie_api: MovieAPI):
    """Добавить фильм в список вечера."""
    nights = NightRepository(db)
    movies = MovieRepository(db)
    nights.get(night_id).get_member(user.id)  # чужим не тратим запросы к OMDb
    movie = movies.find(body.imdb_id) or movies.add(movie_api.get(body.imdb_id))

    night = nights.get(night_id, for_change=True)
    nomination = night.nominate(night.get_member(user.id), movie)
    nights.add_nomination(night, nomination)
    return nomination_json(night, nomination)


@router.get(
    "/nights/{night_id}/nominations",
    response_model=list[NominationResponse],
    responses=describe_errors(401, 403, 404),
)
def list_nominations(night_id: RowId, user: CurrentUser, db: Database):
    """Фильмы, предложенные на этот вечер."""
    night = NightRepository(db).get(night_id)
    night.get_member(user.id)
    return [nomination_json(night, nomination) for nomination in night.nominations]


@router.delete("/nominations/{nomination_id}", status_code=204, responses=describe_errors(401, 403, 404, 409))
def remove_nomination(nomination_id: RowId, user: CurrentUser, db: Database):
    """Убрать фильм до начала голосования. Только для организатора."""
    nights = NightRepository(db)
    night = nights.get(nights.find_night_id(nomination_id), for_change=True)
    night.remove_nomination(night.get_member(user.id), nomination_id)
    nights.delete_nomination(nomination_id)
