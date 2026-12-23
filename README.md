# MovieNight

Веб-приложение для киновечеров с друзьями. Организатор создаёт вечер и отправляет код, участники предлагают фильмы и голосуют, а приложение считает голоса и сохраняет результат.

![Афиша](docs/screenshots/list.png)

## Что внутри

- **Сервер:** Python, FastAPI, SQLAlchemy, SQLite
- **Интерфейс:** HTML, CSS и JavaScript без фреймворков
- **Внешние API:** [OMDb](https://www.omdbapi.com/) (фильмы и постеры) и [Wikidata](https://www.wikidata.org/) (поиск по русским названиям)
- **Безопасность:** bcrypt, JWT с ограниченным сроком, две роли, лимит запросов

## Установка

Нужен Python 3.12 или новее.

```bash
git clone https://github.com/germanProgq/movienight.git
cd movienight
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Откройте `.env` и заполните две строки:

- `JWT_SECRET`: случайная строка. Создать её можно командой `python -c "import secrets; print(secrets.token_hex(32))"`
- `OMDB_API_KEY`: бесплатный ключ с сайта https://www.omdbapi.com/apikey.aspx

## Запуск

```bash
uvicorn app.main:app --no-proxy-headers
```

Флаг `--no-proxy-headers` не даёт подделать адрес отправителя и обойти лимит запросов.

- Приложение: http://localhost:8000
- Swagger: http://localhost:8000/docs

База `movienight.db` создаётся сама при первом запуске, данные сохраняются после перезапуска. Создать таблицы отдельно можно командой `python -m app.init_db`. Чтобы начать с пустой базы, остановите сервер и удалите файл `movienight.db`.

Чтобы показать двух пользователей на одном компьютере, откройте приложение в двух вкладках: у каждой вкладки свой вход.

## Тесты

```bash
pytest                # все тесты
pytest tests/unit     # только классы, без сервера и базы
pytest tests/api      # только API
```

Тестам не нужны интернет, ключ OMDb и рабочая база.

**Postman:** импортируйте `postman/MovieNight.postman_collection.json`, запустите сервер и нажмите Run collection. Запросы идут по порядку и сами передают токены. Между запусками подождите минуту: вход ограничен 10 запросами в минуту.

## Структура

```
app/
  domain/     классы и правила: User, Member, MovieNight, VotingService
  api/        адреса API, форматы JSON, обработка ошибок
  db/         таблицы и запросы к базе
  auth/       пароли, токены, лимит запросов
  external/   клиент OMDb и Wikidata
  main.py     сборка приложения
frontend/     страницы, стили, анимации
tests/        unit- и API-тесты
postman/      коллекция запросов
docs/         отчёт, диаграммы, OpenAPI, скриншоты
```

## Документация

- [Технический отчёт (PDF)](docs/report.pdf)
- [Диаграмма классов](docs/diagrams/classes.svg), [ER-диаграмма](docs/diagrams/database.svg), [архитектура](docs/diagrams/architecture.svg)
- [OpenAPI](docs/openapi.json)

Отчёт собирается командой `python docs/report/build.py`, для неё нужен Google Chrome.

Данные о фильмах предоставлены OMDb API (CC BY-NC 4.0) и Wikidata (CC0). Шрифты Sofia Sans распространяются по лицензии OFL.
