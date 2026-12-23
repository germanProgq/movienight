"""Хеширование паролей (bcrypt) и токены JWT."""

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app import config
from app.domain.exceptions import AuthenticationError

ALGORITHM = "HS256"


def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


# Проверяется, когда почта не найдена: ответ занимает столько же времени и не выдаёт, есть ли аккаунт
UNKNOWN_USER_HASH = hash_password("unknown user")


def check_password(password, password_hash):
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_token(user_id):
    """Создаёт подписанный токен, который перестаёт работать через TOKEN_MINUTES минут."""
    expires = datetime.now(UTC) + timedelta(minutes=config.TOKEN_MINUTES)
    return jwt.encode({"sub": str(user_id), "exp": expires}, config.JWT_SECRET, ALGORITHM)


def read_token(token):
    """Проверяет подпись и срок действия, возвращает id пользователя."""
    try:
        data = jwt.decode(token, config.JWT_SECRET, [ALGORITHM], options={"require": ["sub", "exp"]})
        return int(data["sub"])
    except jwt.ExpiredSignatureError:
        raise AuthenticationError("Время входа истекло. Войдите снова.")
    except (jwt.InvalidTokenError, ValueError):
        raise AuthenticationError("Неверный токен. Войдите снова.")
