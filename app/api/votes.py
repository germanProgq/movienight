"""Голоса и результаты."""

from fastapi import APIRouter

from app.api.errors import describe_errors
from app.api.schemas import ResultsResponse, RowId, VoteRequest, VoteResponse
from app.api.serializers import results_json
from app.auth.dependencies import CurrentUser, Database
from app.db.repositories import NightRepository
from app.domain.voting import VotingService

router = APIRouter(prefix="/nights/{night_id}", tags=["Голосование"])


@router.post("/votes", status_code=201, response_model=VoteResponse, responses=describe_errors(401, 403, 404, 409))
def cast_vote(night_id: RowId, body: VoteRequest, user: CurrentUser, db: Database):
    """Проголосовать за фильм из списка."""
    nights = NightRepository(db)
    night = nights.get(night_id, for_change=True)
    vote = VotingService(night).cast(night.get_member(user.id), body.nomination_id)
    nights.add_vote(night, vote)
    return {"nomination_id": vote.nomination_id}


@router.put("/votes/me", response_model=VoteResponse, responses=describe_errors(401, 403, 404, 409))
def change_vote(night_id: RowId, body: VoteRequest, user: CurrentUser, db: Database):
    """Изменить свой голос."""
    nights = NightRepository(db)
    night = nights.get(night_id, for_change=True)
    vote = VotingService(night).change(night.get_member(user.id), body.nomination_id)
    nights.change_vote(vote)
    return {"nomination_id": vote.nomination_id}


@router.delete("/votes/me", status_code=204, responses=describe_errors(401, 403, 404, 409))
def withdraw_vote(night_id: RowId, user: CurrentUser, db: Database):
    """Отозвать свой голос."""
    nights = NightRepository(db)
    night = nights.get(night_id, for_change=True)
    member = night.get_member(user.id)
    VotingService(night).withdraw(member)
    nights.delete_vote(member)


@router.get("/results", response_model=ResultsResponse, responses=describe_errors(401, 403, 404, 409))
def get_results(night_id: RowId, user: CurrentUser, db: Database):
    """Подсчёт голосов и итог. До конца голосования результаты скрыты."""
    night = NightRepository(db).get(night_id)
    night.get_member(user.id)
    return results_json(night, VotingService(night).results())


@router.patch("/winner", response_model=ResultsResponse, responses=describe_errors(401, 403, 404, 409))
def choose_winner(night_id: RowId, body: VoteRequest, user: CurrentUser, db: Database):
    """Выбрать победителя при ничьей. Только для организатора."""
    nights = NightRepository(db)
    night = nights.get(night_id, for_change=True)
    voting = VotingService(night)
    voting.settle_tie(night.get_member(user.id), body.nomination_id)
    nights.save(night)
    return results_json(night, voting.results())
