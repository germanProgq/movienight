"""Киновечера, их участники и этапы."""

from math import ceil
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from app.api.errors import describe_errors
from app.api.schemas import (
    JoinRequest,
    MemberResponse,
    NightListResponse,
    NightRequest,
    NightResponse,
    RowId,
    StatusRequest,
)
from app.api.serializers import night_json
from app.auth.dependencies import CurrentUser, Database
from app.db.repositories import NightRepository
from app.domain.members import Organizer, Participant
from app.domain.night import MovieNight, NightStatus
from app.domain.voting import VotingService

router = APIRouter(prefix="/nights", tags=["Киновечера"])


@router.get("", response_model=NightListResponse, responses=describe_errors(401))
def list_nights(
    user: CurrentUser,
    db: Database,
    status: Annotated[NightStatus | None, Query(description="Этап вечера")] = None,
    role: Annotated[Literal["organizer", "participant"] | None, Query(description="Моя роль")] = None,
    q: Annotated[str, Query(max_length=60, description="Часть названия")] = "",
    sort: Annotated[Literal["date", "-date", "title"], Query(description="Минус означает обратный порядок")] = "date",
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
):
    """Мои киновечера: поиск, фильтры, сортировка и страницы."""
    nights, total = NightRepository(db).list_for_user(user.id, status, role, q.strip(), sort, page, page_size)
    return {
        "items": [night_json(night, night.get_member(user.id)) for night in nights],
        "total": total,
        "page": page,
        "pages": ceil(total / page_size),
    }


@router.post("", status_code=201, response_model=NightResponse, responses=describe_errors(401))
def create_night(body: NightRequest, user: CurrentUser, db: Database, response: Response):
    """Создать вечер. Автор становится организатором и получает код приглашения."""
    night = MovieNight.plan(body.title, body.date)
    organizer = Organizer(user.id, user.display_name)
    night.add_member(organizer)
    NightRepository(db).add(night, organizer)
    response.headers["Location"] = f"/api/v1/nights/{night.id}"
    return night_json(night, organizer)


@router.post("/join", response_model=NightResponse, responses=describe_errors(401, 404, 409))
def join_night(body: JoinRequest, user: CurrentUser, db: Database):
    """Присоединиться к вечеру по коду приглашения."""
    nights = NightRepository(db)
    night = nights.get_by_code(MovieNight.normalize_code(body.invite_code))
    participant = Participant(user.id, user.display_name)
    night.join(participant)
    nights.add_member(night, participant)
    return night_json(night, participant)


@router.get("/{night_id}", response_model=NightResponse, responses=describe_errors(401, 403, 404))
def get_night(night_id: RowId, user: CurrentUser, db: Database):
    """Подробности вечера."""
    night = NightRepository(db).get(night_id)
    return night_json(night, night.get_member(user.id))


@router.put("/{night_id}", response_model=NightResponse, responses=describe_errors(401, 403, 404, 409))
def update_night(night_id: RowId, body: NightRequest, user: CurrentUser, db: Database):
    """Изменить название и дату. Только для организатора."""
    nights = NightRepository(db)
    night = nights.get(night_id, for_change=True)
    member = night.get_member(user.id)
    night.update(member, body.title, body.date)
    nights.save(night)
    return night_json(night, member)


@router.delete("/{night_id}", status_code=204, responses=describe_errors(401, 403, 404))
def delete_night(night_id: RowId, user: CurrentUser, db: Database):
    """Удалить вечер вместе с фильмами и голосами. Только для организатора."""
    nights = NightRepository(db)
    night = nights.get(night_id, for_change=True)
    night.get_member(user.id).require_manager()
    nights.delete(night)


@router.get("/{night_id}/members", response_model=list[MemberResponse], responses=describe_errors(401, 403, 404))
def list_members(night_id: RowId, user: CurrentUser, db: Database):
    """Участники вечера и их роли."""
    night = NightRepository(db).get(night_id)
    night.get_member(user.id)
    return [{"id": member.id, "display_name": member.display_name, "role": member.role} for member in night.members]


@router.patch("/{night_id}/status", response_model=NightResponse, responses=describe_errors(401, 403, 404, 409))
def change_status(night_id: RowId, body: StatusRequest, user: CurrentUser, db: Database):
    """Открыть или закрыть голосование. Только для организатора."""
    nights = NightRepository(db)
    night = nights.get(night_id, for_change=True)
    member = night.get_member(user.id)
    if body.status == NightStatus.CLOSED:
        VotingService(night).close(member)
    else:
        night.change_status(member, body.status)
    nights.save(night)
    return night_json(night, member)
