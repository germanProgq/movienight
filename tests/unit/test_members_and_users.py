"""Инициализация, проверка полей, наследование и полиморфизм."""

import pytest

from app.domain.exceptions import AccessDeniedError, InvalidDataError, MovieNightError
from app.domain.members import Member, Organizer, Participant
from app.domain.user import User


def test_user_is_created_with_clean_data():
    user = User("  Аня ", " Anya@Example.com ", "hash", id=7)
    assert (user.id, user.display_name, user.email) == (7, "Аня", "anya@example.com")


@pytest.mark.parametrize("name, email", [("А", "a@example.com"), ("Я" * 41, "a@example.com"), ("Аня", "не почта")])
def test_user_rejects_invalid_data(name, email):
    with pytest.raises(InvalidDataError):
        User(name, email, "hash")


def test_invalid_change_keeps_old_name():
    user = User("Аня", "anya@example.com", "hash")
    with pytest.raises(InvalidDataError):
        user.display_name = " "
    assert user.display_name == "Аня"


def test_password_hash_is_read_only():
    user = User("Аня", "anya@example.com", "hash")
    with pytest.raises(AttributeError):
        user.password_hash = "other"


def test_abstract_member_cannot_be_created():
    with pytest.raises(TypeError):
        Member(1, "Аня")


def test_roles_answer_can_manage_differently():
    members = [Organizer(1, "Аня"), Participant(2, "Боря")]
    assert [member.can_manage() for member in members] == [True, False]


def test_organizer_extends_participant_permissions():
    organizer, participant = Organizer(1, "Аня"), Participant(2, "Боря")
    assert participant.permissions() < organizer.permissions()  # строгое подмножество
    assert "settle_tie" in organizer.permissions() - participant.permissions()


def test_same_check_works_for_both_roles():
    Organizer(1, "Аня").require_manager()
    with pytest.raises(AccessDeniedError):
        Participant(2, "Боря").require_manager()


def test_member_factory_picks_class_by_role():
    assert isinstance(Member.create("organizer", 1, "Аня"), Organizer)
    assert isinstance(Member.create("participant", 1, "Аня"), Participant)
    with pytest.raises(InvalidDataError):
        Member.create("admin", 1, "Аня")


def test_custom_exceptions_share_one_base():
    assert issubclass(AccessDeniedError, MovieNightError)
    assert AccessDeniedError("нельзя").message == "нельзя"
