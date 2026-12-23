"""Подключение к SQLite."""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app import config
from app.db.models import Base

# hide_parameters: почта и хеш пароля не попадут в журнал вместе с ошибкой
engine = create_engine(config.DATABASE_URL, hide_parameters=True)
SessionLocal = sessionmaker(engine)


@event.listens_for(engine, "connect")
def prepare_connection(connection, _):
    # SQLite проверяет внешние ключи, только если это включить
    connection.execute("PRAGMA foreign_keys = ON")
    # Встроенная lower() не понимает кириллицу, поэтому берём её из Python
    connection.create_function("lower", 1, lambda text: text.lower() if text else text)


def create_tables():
    """Создаёт таблицы, которых ещё нет. Существующие данные не трогает."""
    Base.metadata.create_all(engine)


def get_db():
    """Выдаёт сессию на один запрос и закрывает её даже после ошибки."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
