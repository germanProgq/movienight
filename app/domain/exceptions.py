"""Собственные исключения приложения."""


class MovieNightError(Exception):
    """Базовая ошибка. Все остальные наследуются от неё."""

    code = "error"

    def __init__(self, message):
        super().__init__(message)
        self.message = message


class InvalidDataError(MovieNightError):
    """Переданы неправильные данные, например пустое название."""

    code = "invalid_data"


class AuthenticationError(MovieNightError):
    """Пользователь не вошёл в систему или токен не подходит."""

    code = "unauthorized"


class AccessDeniedError(MovieNightError):
    """У пользователя нет прав на это действие."""

    code = "forbidden"


class NotFoundError(MovieNightError):
    """Запрошенный объект не существует."""

    code = "not_found"


class RuleViolationError(MovieNightError):
    """Действие нарушает правила киновечера."""

    code = "conflict"


class MovieAPIError(MovieNightError):
    """Внешний сервис с фильмами не ответил или ответил ошибкой."""

    code = "movie_api_unavailable"
