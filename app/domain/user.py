"""Пользователь приложения."""

import re

from app.domain.exceptions import InvalidDataError


class User:
    """Хранит данные аккаунта и проверяет их при каждом изменении."""

    MIN_NAME_LENGTH = 2
    MAX_NAME_LENGTH = 40

    def __init__(self, display_name, email, password_hash, id=None):
        self.id = id
        self.display_name = display_name  # вызывает проверку в setter
        self.email = email
        self._password_hash = password_hash

    @property
    def display_name(self):
        return self._display_name

    @display_name.setter
    def display_name(self, value):
        name = value.strip()
        if not self.MIN_NAME_LENGTH <= len(name) <= self.MAX_NAME_LENGTH:
            raise InvalidDataError(
                f"Имя должно быть от {self.MIN_NAME_LENGTH} до {self.MAX_NAME_LENGTH} символов."
            )
        self._display_name = name

    @property
    def email(self):
        return self._email

    @email.setter
    def email(self, value):
        email = self.normalize_email(value)
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise InvalidDataError("Укажите почту в формате name@example.com.")
        self._email = email

    @property
    def password_hash(self):
        """Хеш можно прочитать, но нельзя заменить снаружи."""
        return self._password_hash

    @staticmethod
    def normalize_email(value):
        return value.strip().lower()
