"""Запросы к базе. Репозитории превращают строки таблиц в объекты из app/domain и обратно."""

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.sqlite import insert

from app.db.models import MembershipRow, MovieRow, NightRow, NominationRow, UserRow, VoteRow
from app.domain.exceptions import NotFoundError
from app.domain.members import Member
from app.domain.movie import Movie, Nomination
from app.domain.night import MovieNight
from app.domain.user import User
from app.domain.voting import Vote


class UserRepository:
    def __init__(self, db):
        self.db = db

    def add(self, user):
        row = UserRow(display_name=user.display_name, email=user.email, password_hash=user.password_hash)
        self.db.add(row)
        self.db.commit()
        user.id = row.id
        return user

    def find_by_email(self, email):
        return self._to_user(self.db.scalar(select(UserRow).where(UserRow.email == email)))

    def find_by_id(self, user_id):
        return self._to_user(self.db.get(UserRow, user_id))

    @staticmethod
    def _to_user(row):
        return User(row.display_name, row.email, row.password_hash, row.id) if row else None


class MovieRepository:
    def __init__(self, db):
        self.db = db

    def find(self, imdb_id):
        row = self.db.scalar(select(MovieRow).where(MovieRow.imdb_id == imdb_id))
        return to_movie(row) if row else None

    def add(self, movie):
        """Если этот фильм в тот же момент сохранил кто-то другой, берём уже готовую запись."""
        values = {"imdb_id": movie.imdb_id, "title": movie.title, "year": movie.year, "poster_url": movie.poster_url}
        self.db.execute(insert(MovieRow).values(values).on_conflict_do_nothing())
        self.db.commit()
        return self.find(movie.imdb_id)


class NightRepository:
    SORTING = {
        "date": NightRow.date.asc(),
        "-date": NightRow.date.desc(),
        "title": func.lower(NightRow.title).asc(),
    }

    def __init__(self, db):
        self.db = db

    # Чтение

    def get(self, night_id, for_change=False):
        """Собирает объект MovieNight со всеми участниками, фильмами и голосами."""
        if for_change:
            # Эта запись занимает базу до commit(), поэтому два запроса не изменят вечер одновременно
            self.db.execute(update(NightRow).where(NightRow.id == night_id).values(status=NightRow.status))
        row = self.db.get(NightRow, night_id, populate_existing=True)  # всегда свежие данные
        if row is None:
            raise NotFoundError("Киновечер не найден.")
        night = MovieNight(row.title, row.date, row.invite_code, row.status, row.winner_id, row.id)
        night.load(self._members(night_id), self._nominations(night_id), self._votes(night_id))
        return night

    def get_by_code(self, invite_code):
        night_id = self.db.scalar(select(NightRow.id).where(NightRow.invite_code == invite_code))
        if night_id is None:
            raise NotFoundError("Вечер с таким кодом не найден. Проверьте код.")
        return self.get(night_id, for_change=True)

    def list_for_user(self, user_id, status=None, role=None, search="", sort="date", page=1, page_size=10):
        """Возвращает кортеж: вечера одной страницы и общее их число."""
        query = (
            select(NightRow.id)
            .join(MembershipRow, MembershipRow.night_id == NightRow.id)
            .where(MembershipRow.user_id == user_id)
        )
        if status:
            query = query.where(NightRow.status == status)
        if role:
            query = query.where(MembershipRow.role == role)
        if search:
            query = query.where(func.lower(NightRow.title).contains(search.lower(), autoescape=True))

        total = self.db.scalar(select(func.count()).select_from(query.subquery()))
        page_query = query.order_by(self.SORTING[sort], NightRow.id).limit(page_size).offset((page - 1) * page_size)
        # shortcut: несколько запросов на каждый вечер, для страниц больше 50 вечеров нужен один общий JOIN
        nights = [self.get(night_id) for night_id in self.db.scalars(page_query).all()]
        return nights, total

    def _members(self, night_id):
        rows = self.db.scalars(
            select(MembershipRow).where(MembershipRow.night_id == night_id).order_by(MembershipRow.id)
        )
        return [Member.create(row.role, row.user_id, row.user.display_name, row.id) for row in rows]

    def _nominations(self, night_id):
        rows = self.db.scalars(
            select(NominationRow).where(NominationRow.night_id == night_id).order_by(NominationRow.id)
        )
        return [Nomination(to_movie(row.movie), row.member_id, row.id) for row in rows]

    def _votes(self, night_id):
        rows = self.db.scalars(select(VoteRow).where(VoteRow.night_id == night_id))
        return [Vote(row.member_id, row.nomination_id) for row in rows]

    # Запись

    def add(self, night, organizer):
        row = NightRow(title=night.title, date=night.date, invite_code=night.invite_code, status=night.status)
        self.db.add(row)
        self.db.flush()  # база выдаёт id, но транзакция ещё не закончена
        night.id = row.id
        self.add_member(night, organizer)

    def save(self, night):
        """Сохраняет название, дату, этап и победителя."""
        self.db.execute(
            update(NightRow)
            .where(NightRow.id == night.id)
            .values(title=night.title, date=night.date, status=night.status, winner_id=night.winner_id)
        )
        self.db.commit()

    def delete(self, night):
        """Участники, фильмы и голоса удаляются вместе с вечером (ON DELETE CASCADE)."""
        self.db.execute(delete(NightRow).where(NightRow.id == night.id))
        self.db.commit()

    def add_member(self, night, member):
        row = MembershipRow(user_id=member.user_id, night_id=night.id, role=member.role)
        self.db.add(row)
        self.db.commit()
        member.id = row.id

    def add_nomination(self, night, nomination):
        row = NominationRow(night_id=night.id, movie_id=nomination.movie.id, member_id=nomination.member_id)
        self.db.add(row)
        self.db.commit()
        nomination.id = row.id

    def find_night_id(self, nomination_id):
        night_id = self.db.scalar(select(NominationRow.night_id).where(NominationRow.id == nomination_id))
        if night_id is None:
            raise NotFoundError("Такого фильма нет в списке.")
        return night_id

    def delete_nomination(self, nomination_id):
        self.db.execute(delete(NominationRow).where(NominationRow.id == nomination_id))
        self.db.commit()

    def add_vote(self, night, vote):
        self.db.add(VoteRow(night_id=night.id, member_id=vote.member_id, nomination_id=vote.nomination_id))
        self.db.commit()

    def change_vote(self, vote):
        self.db.execute(
            update(VoteRow).where(VoteRow.member_id == vote.member_id).values(nomination_id=vote.nomination_id)
        )
        self.db.commit()

    def delete_vote(self, member):
        self.db.execute(delete(VoteRow).where(VoteRow.member_id == member.id))
        self.db.commit()


def to_movie(row):
    return Movie(row.imdb_id, row.title, row.year, row.poster_url, row.id)
