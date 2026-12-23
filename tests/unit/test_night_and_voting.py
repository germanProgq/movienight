"""Правила киновечера и голосования. Веб-сервер и база здесь не нужны."""

from datetime import datetime, timedelta

import pytest

from app.domain.exceptions import AccessDeniedError, InvalidDataError, NotFoundError, RuleViolationError
from app.domain.members import Organizer, Participant
from app.domain.movie import Movie
from app.domain.night import MovieNight, NightStatus
from app.domain.voting import VotingService

TOMORROW = datetime.now() + timedelta(days=1)


@pytest.fixture
def group():
    """Организатор и три участника."""
    return [Organizer(1, "Аня", id=1), *(Participant(n, f"Друг {n}", id=n) for n in (2, 3, 4))]


@pytest.fixture
def night(group):
    """Вечер с тремя фильмами. В приложении id выдаёт база, здесь мы ставим их сами."""
    night = MovieNight.plan("Фантастика", TOMORROW)
    for member in group:
        night.add_member(member)
    for number, title in enumerate(["Arrival", "Spirited Away", "Alien"], start=1):
        night.nominate(group[0], Movie(f"tt000000{number}", title)).id = number
    return night


def vote_all(night, group, choices):
    night.change_status(group[0], NightStatus.VOTING)
    voting = VotingService(night)
    for member, choice in zip(group, choices):
        voting.cast(member, choice)
    return voting


def test_new_night_has_code_and_first_status():
    night = MovieNight.plan(" Фантастика ", TOMORROW)
    assert night.title == "Фантастика"
    assert night.status == NightStatus.NOMINATING
    assert len(night.invite_code) == MovieNight.CODE_LENGTH
    assert set(night.invite_code) <= set(MovieNight.CODE_ALPHABET)


def test_night_rejects_past_date_and_empty_title():
    with pytest.raises(InvalidDataError):
        MovieNight.plan("Фантастика", datetime.now() - timedelta(days=1))
    with pytest.raises(InvalidDataError):
        MovieNight.plan("   ", TOMORROW)


def test_status_cannot_be_assigned_directly(night):
    with pytest.raises(AttributeError):
        night.status = NightStatus.CLOSED


def test_nominations_list_is_a_copy(night):
    night.nominations.clear()
    assert len(night.nominations) == 3


def test_same_movie_cannot_be_added_twice(night, group):
    with pytest.raises(RuleViolationError):
        night.nominate(group[1], Movie("tt0000001", "Arrival"))


def test_organizer_removes_film_but_participant_cannot(night, group):
    with pytest.raises(AccessDeniedError):
        night.remove_nomination(group[1], 1)
    night.remove_nomination(group[0], 1)
    assert [nomination.id for nomination in night.nominations] == [2, 3]


def test_shortlist_is_locked_after_voting_starts(night, group):
    night.change_status(group[0], NightStatus.VOTING)
    with pytest.raises(RuleViolationError):
        night.nominate(group[0], Movie("tt0000009", "Solaris"))
    with pytest.raises(RuleViolationError):
        night.remove_nomination(group[0], 1)


def test_voting_needs_two_films(group):
    night = MovieNight.plan("Фантастика", TOMORROW)
    night.nominate(group[0], Movie("tt0000001", "Arrival"))
    with pytest.raises(RuleViolationError):
        night.change_status(group[0], NightStatus.VOTING)


def test_statuses_cannot_be_skipped_or_reversed(night, group):
    with pytest.raises(RuleViolationError):
        night.change_status(group[0], NightStatus.CLOSED)
    voting = vote_all(night, group, [1])
    voting.close(group[0])
    with pytest.raises(RuleViolationError):
        night.change_status(group[0], NightStatus.VOTING)


def test_voting_cannot_close_without_votes(night, group):
    night.change_status(group[0], NightStatus.VOTING)
    with pytest.raises(RuleViolationError):
        VotingService(night).close(group[0])


def test_member_has_one_vote_and_can_change_or_withdraw_it(night, group):
    voting = vote_all(night, group, [1])
    with pytest.raises(RuleViolationError):
        voting.cast(group[0], 2)
    voting.change(group[0], 2)
    assert night.get_vote(1).nomination_id == 2
    voting.withdraw(group[0])
    assert night.votes == []
    with pytest.raises(NotFoundError):
        voting.withdraw(group[0])


def test_vote_for_unknown_film_is_rejected(night, group):
    with pytest.raises(NotFoundError):
        vote_all(night, group, [99])


def test_results_are_hidden_until_voting_closes(night, group):
    voting = vote_all(night, group, [1, 1, 2])
    with pytest.raises(RuleViolationError):
        voting.results()


def test_film_with_most_votes_wins(night, group):
    voting = vote_all(night, group, [2, 2, 1])
    voting.close(group[0])
    results = voting.results()
    assert results["outcome"] == "winner"
    assert night.winner_id == 2
    assert [(film["nomination"].id, film["votes"], film["percent"]) for film in results["films"]] == [
        (2, 2, 67),
        (1, 1, 33),
        (3, 0, 0),
    ]


def test_organizer_settles_tie_only_among_leaders(night, group):
    voting = vote_all(night, group, [1, 1, 2, 2])
    voting.close(group[0])
    assert voting.results()["outcome"] == "tie"
    with pytest.raises(AccessDeniedError):
        voting.settle_tie(group[1], 1)
    with pytest.raises(RuleViolationError):
        voting.settle_tie(group[0], 3)
    voting.settle_tie(group[0], 2)
    assert night.winner_id == 2
    assert [film["votes"] for film in voting.results()["films"]] == [2, 2, 0]
    with pytest.raises(RuleViolationError):
        voting.settle_tie(group[0], 1)


def test_nobody_joins_closed_night(night, group):
    vote_all(night, group, [1]).close(group[0])
    with pytest.raises(RuleViolationError):
        night.join(Participant(9, "Опоздавший"))
