"""Определяет, кто отправил запрос."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.security import read_token
from app.db.database import get_db
from app.db.repositories import UserRepository
from app.domain.exceptions import AuthenticationError
from app.domain.user import User

bearer = HTTPBearer(auto_error=False, description="Токен из ответа POST /auth/login")


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
):
    """Читает заголовок Authorization: Bearer <токен>."""
    if credentials is None:
        raise AuthenticationError("Войдите, чтобы продолжить.")
    user = UserRepository(db).find_by_id(read_token(credentials.credentials))
    if user is None:
        raise AuthenticationError("Аккаунт не найден. Войдите снова.")
    return user


# Короткие имена для параметров в endpoint-функциях
Database = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
