"""Участники киновечера: абстрактный Member и две роли."""

from abc import ABC, abstractmethod

from app.domain.exceptions import AccessDeniedError, InvalidDataError


class Member(ABC):
    """Участие одного пользователя в одном киновечере."""

    role = "member"

    def __init__(self, user_id, display_name, id=None):
        self.id = id
        self.user_id = user_id
        self.display_name = display_name

    @abstractmethod
    def can_manage(self):
        """Может ли участник управлять вечером? Каждая роль отвечает по-своему."""

    def permissions(self):
        """Права, которые есть у любого участника."""
        return {"nominate", "vote", "view"}

    def require_manager(self):
        """Одна и та же проверка работает для любой роли (полиморфизм)."""
        if not self.can_manage():
            raise AccessDeniedError("Это может сделать только организатор вечера.")

    @staticmethod
    def create(role, user_id, display_name, id=None):
        """Создаёт объект нужного класса по названию роли из базы."""
        try:
            member_class = MEMBER_CLASSES[role]
        except KeyError:
            raise InvalidDataError(f"Неизвестная роль: {role}.")
        return member_class(user_id, display_name, id)


class Participant(Member):
    """Обычный участник: предлагает фильмы и голосует."""

    role = "participant"

    def can_manage(self):
        return False


class Organizer(Member):
    """Организатор: умеет всё, что участник, и управляет вечером."""

    role = "organizer"

    def can_manage(self):
        return True

    def permissions(self):
        """Расширяет права родительского класса."""
        return super().permissions() | {"edit", "delete", "remove_film", "change_status", "settle_tie"}


MEMBER_CLASSES = {
    Organizer.role: Organizer,
    Participant.role: Participant,
}
