"""Настройки для тестов задаются до загрузки приложения, чтобы не трогать рабочую базу."""

import os
import tempfile
from functools import partial

import bcrypt

os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"
os.environ["OMDB_API_KEY"] = "test-key"
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["REQUESTS_PER_MINUTE"] = "300"
os.environ["LOGINS_PER_MINUTE"] = "10"
os.environ["SEARCHES_PER_MINUTE"] = "20"
os.environ["ALLOWED_ORIGINS"] = "http://localhost:8000"

# В приложении хеширование намеренно медленное. Для тестов хватит минимальной сложности
bcrypt.gensalt = partial(bcrypt.gensalt, rounds=4)
