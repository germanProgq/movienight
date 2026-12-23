"""Точка входа: собирает приложение из модулей."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import config
from app.api import auth, movies, nights, votes
from app.api.errors import add_error_handlers, error_response
from app.auth.rate_limit import RateLimiter
from app.db.database import create_tables

logging.basicConfig(level=logging.INFO)
# httpx пишет в журнал полный адрес запроса, а в нём есть ключ API
logging.getLogger("httpx").setLevel(logging.WARNING)

API_PREFIX = "/api/v1"
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

all_requests = RateLimiter(config.REQUESTS_PER_MINUTE)
login_requests = RateLimiter(config.LOGINS_PER_MINUTE)
search_requests = RateLimiter(config.SEARCHES_PER_MINUTE)  # бережёт дневной лимит ключа OMDb


def choose_limiter(path):
    if path.startswith(f"{API_PREFIX}/auth"):
        return login_requests
    if path.startswith(f"{API_PREFIX}/movies"):
        return search_requests
    return all_requests


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_tables()
    yield


app = FastAPI(
    title="MovieNight API",
    version="1.0.0",
    description="Планировщик киновечеров: общий список фильмов, голосование и результаты. "
    "Чтобы вызвать защищённые методы, войдите через /auth/login и вставьте токен в Authorize.",
    lifespan=lifespan,
)


@app.middleware("http")
async def limit_requests(request: Request, call_next):
    """Проверяет лимит запросов к API до их обработки."""
    if not request.url.path.startswith(API_PREFIX) or request.method == "OPTIONS":
        return await call_next(request)
    wait = choose_limiter(request.url.path).seconds_to_wait(request.client.host)
    if wait:
        return error_response(
            429, "too_many_requests", f"Слишком много запросов. Повторите через {wait} с.", {"Retry-After": str(wait)}
        )
    return await call_next(request)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    # Swagger загружает свои файлы с другого сайта, поэтому на /docs это правило не действует
    if request.url.path != "/docs":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' https: data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

add_error_handlers(app)

for module in (auth, nights, movies, votes):
    app.include_router(module.router, prefix=API_PREFIX)

# Подключается последним, чтобы не перехватить адреса API
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True))
