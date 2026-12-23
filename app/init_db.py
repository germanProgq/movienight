"""Создание базы вручную: python -m app.init_db"""

from app.db.database import create_tables, engine

if __name__ == "__main__":
    create_tables()
    print(f"База готова: {engine.url}")
