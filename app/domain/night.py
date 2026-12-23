"""Киновечер: дата, код приглашения, список фильмов и этапы."""

import secrets
from datetime import datetime
from enum import StrEnum

from app.domain.exceptions import (
    AccessDeniedError,
    InvalidDataError,
    NotFoundError,
    RuleViolationError,
)
from app.domain.movie import Nomination


class NightStatus(StrEnum):
    NOMINATING = "nominating"
    VOTING = "voting"
    CLOSED = "closed"


class MovieNight:
    """Главный класс приложения. Следит, чтобы вечер всегда был в правильном состоянии."""

    CODE_LENGTH = 6
    # Без похожих символов: 0 и O, 1 и I
    CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    MIN_FILMS_TO_VOTE = 2
    MAX_TITLE_LENGTH = 60
    # Из какого этапа в какой можно перейти
    NEXT_STATUS = {
        NightStatus.NOMINATING: NightStatus.VOTING,
        NightStatus.VOTING: NightStatus.CLOSED,
    }

    def __init__(self, title, date, invite_code, status=NightStatus.NOMINATING, winner_id=None, id=None):
        self.id = id
        self.title = title
        self._date = date
        self._invite_code = invite_code
        self._status = NightStatus(status)
        self._winner_id = winner_id
        self._members = {}  # словарь: user_id -> Member
        self._nominations = []  # список Nomination в порядке добавления
        self._votes = {}  # словарь: member_id -> Vote

    @classmethod
    def plan(cls, title, date):
        """Создаёт новый вечер: проверяет дату и придумывает код приглашения."""
        night = cls(title, date, cls.generate_invite_code())
        night.date = date
        return night

    @classmethod
    def generate_invite_code(cls):
        return "".join(secrets.choice(cls.CODE_ALPHABET) for _ in range(cls.CODE_LENGTH))

    @staticmethod
    def normalize_code(code):
        return code.strip().upper()

    # Свойства

    @property
    def title(self):
        return self._title

    @title.setter
    def title(self, value):
        title = value.strip()
        if not title or len(title) > self.MAX_TITLE_LENGTH:
            raise InvalidDataError(f"Название должно быть от 1 до {self.MAX_TITLE_LENGTH} символов.")
        self._title = title

    @property
    def date(self):
        return self._date

    @date.setter
    def date(self, value):
        if value.date() < datetime.now().date():
            raise InvalidDataError("Дата вечера уже прошла. Выберите сегодняшний день или позже.")
        self._date = value

    @property
    def invite_code(self):
        return self._invite_code

    @property
    def status(self):
        """Этап меняется только через change_status()."""
        return self._status

    @property
    def winner_id(self):
        return self._winner_id

    @property
    def members(self):
        return list(self._members.values())

    @property
    def nominations(self):
        """Копия списка, чтобы его нельзя было изменить в обход правил."""
        return list(self._nominations)

    @property
    def votes(self):
        return list(self._votes.values())

    # Участники

    def add_member(self, member):
        if member.user_id in self._members:
            raise RuleViolationError("Вы уже участвуете в этом вечере.")
        self._members[member.user_id] = member

    def join(self, member):
        """Новый участник приходит по коду, пока вечер не завершён."""
        if self._status == NightStatus.CLOSED:
            raise RuleViolationError("Голосование уже закончилось, присоединиться нельзя.")
        self.add_member(member)

    def get_member(self, user_id):
        if user_id not in self._members:
            raise AccessDeniedError("Вы не участвуете в этом вечере.")
        return self._members[user_id]

    # Управление вечером

    def update(self, member, title, date):
        member.require_manager()
        if self._status == NightStatus.CLOSED:
            raise RuleViolationError("Завершённый вечер нельзя изменить.")
        self.title = title
        if date != self._date:
            self.date = date

    def change_status(self, member, new_status):
        """Правило: этапы идут только вперёд, пропускать их нельзя."""
        member.require_manager()
        if self.NEXT_STATUS.get(self._status) != new_status:
            raise RuleViolationError("Этапы идут по порядку: выбор фильмов, голосование, результат.")
        if new_status == NightStatus.VOTING and len(self._nominations) < self.MIN_FILMS_TO_VOTE:
            raise RuleViolationError(f"Добавьте хотя бы {self.MIN_FILMS_TO_VOTE} фильма, чтобы начать голосование.")
        if new_status == NightStatus.CLOSED and not self._votes:
            raise RuleViolationError("Ещё никто не проголосовал. Дождитесь хотя бы одного голоса.")
        self._status = NightStatus(new_status)

    def set_winner(self, nomination_id):
        if self._status != NightStatus.CLOSED or self._winner_id is not None:
            raise RuleViolationError("Победителя можно выбрать один раз и только после голосования.")
        self._winner_id = self.get_nomination(nomination_id).id

    # Фильмы

    def nominate(self, member, movie):
        """Правило: список открыт только до голосования, и фильм в нём не повторяется."""
        self._require_open_shortlist()
        nominated_ids = {nomination.movie.imdb_id for nomination in self._nominations}
        if movie.imdb_id in nominated_ids:
            raise RuleViolationError("Этот фильм уже есть в списке.")
        nomination = Nomination(movie, member.id)
        self._nominations.append(nomination)
        return nomination

    def remove_nomination(self, member, nomination_id):
        member.require_manager()
        self._require_open_shortlist()
        self._nominations.remove(self.get_nomination(nomination_id))

    def get_nomination(self, nomination_id):
        for nomination in self._nominations:
            if nomination.id == nomination_id:
                return nomination
        raise NotFoundError("Такого фильма нет в списке этого вечера.")

    def _require_open_shortlist(self):
        if self._status != NightStatus.NOMINATING:
            raise RuleViolationError("Голосование началось, список фильмов закрыт.")

    # Голоса (правила голосования находятся в VotingService)

    def get_vote(self, member_id):
        return self._votes.get(member_id)

    def put_vote(self, vote):
        self._votes[vote.member_id] = vote

    def delete_vote(self, member_id):
        del self._votes[member_id]

    def load(self, members, nominations, votes):
        """Заполняет вечер данными, которые уже сохранены в базе."""
        self._members = {member.user_id: member for member in members}
        self._nominations = list(nominations)
        self._votes = {vote.member_id: vote for vote in votes}
