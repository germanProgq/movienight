"""Форматы JSON для запросов и ответов. Pydantic проверяет типы и длину полей."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, NaiveDatetime

from app.domain.night import NightStatus

RowId = Annotated[int, Field(ge=1, le=2**63 - 1)]  # больше SQLite не хранит

MAX_PASSWORD_BYTES = 72  # bcrypt не принимает пароли длиннее


def check_password_size(password):
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        raise ValueError("Пароль слишком длинный.")
    return password


# Запросы


class RegisterRequest(BaseModel):
    display_name: str = Field(max_length=100, examples=["Аня"])
    email: str = Field(max_length=200, examples=["anya@example.com"])
    password: Annotated[str, AfterValidator(check_password_size)] = Field(min_length=8, examples=["kinovecher-2026"])


class LoginRequest(BaseModel):
    email: str = Field(max_length=200, examples=["anya@example.com"])
    password: Annotated[str, AfterValidator(check_password_size)] = Field(examples=["kinovecher-2026"])


class NightRequest(BaseModel):
    title: str = Field(min_length=1, max_length=60, examples=["Фантастика у Ани"])
    date: NaiveDatetime = Field(description="Местное время без часового пояса", examples=["2030-12-25T20:00:00"])


class JoinRequest(BaseModel):
    invite_code: str = Field(min_length=1, max_length=20, examples=["K7QM2X"])


class NominationRequest(BaseModel):
    imdb_id: str = Field(pattern=r"^tt\d{7,10}$", examples=["tt2543164"])


class VoteRequest(BaseModel):
    nomination_id: RowId = Field(examples=[1])


class StatusRequest(BaseModel):
    status: Literal["voting", "closed"] = Field(examples=["voting"])


# Ответы


class UserResponse(BaseModel):
    id: int = Field(examples=[1])
    display_name: str = Field(examples=["Аня"])
    email: str = Field(examples=["anya@example.com"])


class TokenResponse(BaseModel):
    access_token: str = Field(examples=["eyJhbGciOiJIUzI1NiIs..."])
    token_type: str = Field(examples=["bearer"])
    expires_in: int = Field(description="Срок действия в секундах", examples=[7200])
    user: UserResponse


class MovieResponse(BaseModel):
    imdb_id: str = Field(examples=["tt2543164"])
    title: str = Field(examples=["Arrival"])
    year: int | None = Field(examples=[2016])
    poster_url: str | None = Field(examples=["https://m.media-amazon.com/images/M/poster.jpg"])


class NominationResponse(BaseModel):
    id: int = Field(examples=[1])
    movie: MovieResponse
    nominated_by: str = Field(examples=["Аня"])


class NightResponse(BaseModel):
    id: int = Field(examples=[1])
    title: str = Field(examples=["Фантастика у Ани"])
    date: NaiveDatetime = Field(examples=["2030-12-25T20:00:00"])
    invite_code: str = Field(examples=["K7QM2X"])
    status: NightStatus
    role: Literal["organizer", "participant"] = Field(description="Моя роль в этом вечере")
    permissions: list[str] = Field(description="Что мне разрешено", examples=[["nominate", "view", "vote"]])
    members_count: int = Field(examples=[4])
    films_count: int = Field(examples=[3])
    votes_count: int = Field(description="Сколько участников проголосовало", examples=[2])
    my_vote: int | None = Field(description="id выбранной мной номинации", examples=[1])
    winner: MovieResponse | None


class NightListResponse(BaseModel):
    items: list[NightResponse]
    total: int = Field(examples=[1])
    page: int = Field(examples=[1])
    pages: int = Field(examples=[1])


class MemberResponse(BaseModel):
    id: int = Field(examples=[1])
    display_name: str = Field(examples=["Аня"])
    role: Literal["organizer", "participant"]


class VoteResponse(BaseModel):
    nomination_id: int = Field(examples=[1])


class FilmResult(BaseModel):
    nomination: NominationResponse
    votes: int = Field(examples=[3])
    percent: int = Field(examples=[38])
    is_leader: bool


class ResultsResponse(BaseModel):
    outcome: Literal["winner", "tie"]
    winner_id: int | None = Field(examples=[1])
    total_votes: int = Field(examples=[8])
    films: list[FilmResult]


class ErrorInfo(BaseModel):
    code: str = Field(examples=["not_found"])
    message: str = Field(examples=["Киновечер не найден."])


class ErrorResponse(BaseModel):
    error: ErrorInfo
