"""Все ошибки приложения отдаются в одном формате: {"error": {"code": ..., "message": ...}}"""

import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException

from app.api.schemas import ErrorResponse
from app.domain.exceptions import (
    AccessDeniedError,
    AuthenticationError,
    InvalidDataError,
    MovieAPIError,
    MovieNightError,
    NotFoundError,
    RuleViolationError,
)

logger = logging.getLogger(__name__)

STATUS_CODES = {
    InvalidDataError: 422,
    AuthenticationError: 401,
    AccessDeniedError: 403,
    NotFoundError: 404,
    RuleViolationError: 409,
    MovieAPIError: 503,
}

DESCRIPTIONS = {
    401: "Нет токена, либо он неверный или истёк",
    403: "Недостаточно прав",
    404: "Объект не найден",
    409: "Действие нарушает правила вечера или данные повторяются",
    422: "Неправильные данные в запросе",
    429: "Слишком много запросов",
    503: "Сервис фильмов недоступен",
}


def describe_errors(*codes):
    """Описание возможных ошибок для Swagger."""
    return {code: {"model": ErrorResponse, "description": DESCRIPTIONS[code]} for code in (*codes, 422, 429)}


def error_response(status, code, message, headers=None):
    return JSONResponse({"error": {"code": code, "message": message}}, status, headers)


def handle_app_error(_: Request, error: MovieNightError):
    status = STATUS_CODES[type(error)]
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return error_response(status, error.code, error.message, headers)


def handle_validation_error(_: Request, error: RequestValidationError):
    fields = {str(item["loc"][-1]) for item in error.errors()}
    return error_response(422, "invalid_data", f"Проверьте поля: {', '.join(sorted(fields))}.")


def handle_database_conflict(_: Request, __: IntegrityError):
    return error_response(409, "conflict", "Такие данные уже есть или только что изменились. Обновите страницу.")


def handle_http_error(_: Request, error: HTTPException):
    messages = {404: "Такого адреса нет.", 405: "Этот метод здесь не поддерживается."}
    return error_response(error.status_code, "http_error", messages.get(error.status_code, "Ошибка запроса."), error.headers)


def handle_unexpected_error(_: Request, error: Exception):
    """Подробности остаются в журнале сервера, пользователь их не видит."""
    logger.error("Необработанная ошибка", exc_info=error)
    return error_response(500, "internal_error", "На сервере произошла ошибка. Попробуйте позже.")


def add_error_handlers(app):
    app.add_exception_handler(MovieNightError, handle_app_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(IntegrityError, handle_database_conflict)
    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
