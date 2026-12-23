"""Таблицы базы данных. Правил голосования здесь нет, они в app/domain."""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]


class NightRow(Base):
    __tablename__ = "movie_nights"
    __table_args__ = (CheckConstraint("status IN ('nominating', 'voting', 'closed')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    date: Mapped[datetime]
    invite_code: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str]
    winner_id: Mapped[int | None] = mapped_column(ForeignKey("nominations.id", ondelete="SET NULL"))


class MembershipRow(Base):
    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "night_id"),  # один пользователь, одно участие
        UniqueConstraint("night_id", "id"),  # нужно для составных внешних ключей ниже
        CheckConstraint("role IN ('organizer', 'participant')"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    night_id: Mapped[int] = mapped_column(ForeignKey("movie_nights.id", ondelete="CASCADE"))
    role: Mapped[str]

    user: Mapped[UserRow] = relationship()


class MovieRow(Base):
    __tablename__ = "movies"

    id: Mapped[int] = mapped_column(primary_key=True)
    imdb_id: Mapped[str] = mapped_column(unique=True)
    title: Mapped[str]
    year: Mapped[int | None]
    poster_url: Mapped[str | None]


class NominationRow(Base):
    __tablename__ = "nominations"
    __table_args__ = (
        UniqueConstraint("night_id", "movie_id"),  # фильм не повторяется в одном вечере
        UniqueConstraint("night_id", "id"),
        # Участник, предложивший фильм, должен быть из этого же вечера
        ForeignKeyConstraint(
            ["night_id", "member_id"], ["memberships.night_id", "memberships.id"], ondelete="CASCADE"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    night_id: Mapped[int] = mapped_column(ForeignKey("movie_nights.id", ondelete="CASCADE"))
    movie_id: Mapped[int] = mapped_column(ForeignKey("movies.id"))
    member_id: Mapped[int]

    movie: Mapped[MovieRow] = relationship()


class VoteRow(Base):
    __tablename__ = "votes"
    __table_args__ = (
        # Участник и фильм должны быть из этого же вечера
        ForeignKeyConstraint(
            ["night_id", "member_id"], ["memberships.night_id", "memberships.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["night_id", "nomination_id"], ["nominations.night_id", "nominations.id"], ondelete="CASCADE"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    night_id: Mapped[int]
    member_id: Mapped[int] = mapped_column(unique=True)  # один участник, один голос
    nomination_id: Mapped[int]
