"""Регистрация и вход."""

from fastapi import APIRouter

from app import config
from app.api.errors import describe_errors
from app.api.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.auth.dependencies import Database
from app.auth.security import UNKNOWN_USER_HASH, check_password, create_token, hash_password
from app.db.repositories import UserRepository
from app.domain.exceptions import AuthenticationError, RuleViolationError
from app.domain.user import User

router = APIRouter(prefix="/auth", tags=["Аккаунт"])


def user_json(user):
    return {"id": user.id, "display_name": user.display_name, "email": user.email}


@router.post("/register", status_code=201, response_model=UserResponse, responses=describe_errors(409))
def register(body: RegisterRequest, db: Database):
    """Создать аккаунт."""
    users = UserRepository(db)
    user = User(body.display_name, body.email, hash_password(body.password))
    if users.find_by_email(user.email):
        raise RuleViolationError("Аккаунт с такой почтой уже есть. Войдите в него.")
    return user_json(users.add(user))


@router.post("/login", response_model=TokenResponse, responses=describe_errors(401))
def login(body: LoginRequest, db: Database):
    """Войти и получить токен."""
    user = UserRepository(db).find_by_email(User.normalize_email(body.email))
    password_is_right = check_password(body.password, user.password_hash if user else UNKNOWN_USER_HASH)
    if not user or not password_is_right:
        raise AuthenticationError("Неверная почта или пароль.")
    return {
        "access_token": create_token(user.id),
        "token_type": "bearer",
        "expires_in": config.TOKEN_MINUTES * 60,
        "user": user_json(user),
    }
