"""Настройки. Секреты читаются из файла .env, в коде их нет."""

import os

from dotenv import load_dotenv

load_dotenv()


def read_required(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Не задана настройка {name}. Скопируйте .env.example в .env и заполните его.")
    return value


JWT_SECRET = read_required("JWT_SECRET")
OMDB_API_KEY = read_required("OMDB_API_KEY")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///movienight.db")
TOKEN_MINUTES = int(os.getenv("TOKEN_MINUTES", "120"))
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:8000").split(",")
REQUESTS_PER_MINUTE = int(os.getenv("REQUESTS_PER_MINUTE", "300"))
LOGINS_PER_MINUTE = int(os.getenv("LOGINS_PER_MINUTE", "10"))
SEARCHES_PER_MINUTE = int(os.getenv("SEARCHES_PER_MINUTE", "20"))
