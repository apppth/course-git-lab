# TaskFlow API

REST API для управления задачами команды: пользователи, проекты, метки, задачи и комментарии.

- Python 3.12, FastAPI, Pydantic
- PostgreSQL 16, SQLAlchemy 2
- Alembic (схема БД создаётся только миграциями)
- Docker и Docker Compose

## Структура

```text
.
├── app/
│   ├── main.py        # приложение FastAPI и /health
│   ├── config.py      # настройки из переменных окружения
│   ├── database.py    # движок SQLAlchemy и сессии
│   ├── models.py      # ORM-модели пяти таблиц
│   ├── schemas.py     # Pydantic-модели запросов и ответов
│   ├── logging_config.py  # настройка логирования
│   ├── crud.py        # общие помощники: 404, 409, CRUD
│   └── routers/       # роутеры users, projects, labels, tasks, comments
├── tests/            # тесты pytest
├── alembic/
│   ├── env.py
│   └── versions/      # начальная миграция 0001_initial
├── alembic.ini
├── pyproject.toml    # настройки ruff, mypy и pytest
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .env.example
├── requirements.txt
└── requirements-dev.txt   # зависимости для тестов и проверок
```

## Запуск в Docker Compose

Нужны установленные Docker и Docker Compose.

```bash
cp .env.example .env          # значения по умолчанию уже рабочие
docker compose up --build
```

При старте контейнера `api` автоматически выполняется `alembic upgrade head`, затем
API запускается на `http://localhost:8000`. Интерактивная документация — `http://localhost:8000/docs`.

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

Остановить: `Ctrl+C` или `docker compose down`. Данные PostgreSQL лежат в именованном
volume `pgdata` и сохраняются между перезапусками. Удалить их вместе с volume: `docker compose down -v`.

### Переменные окружения

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `POSTGRES_USER` | `taskflow` | пользователь БД |
| `POSTGRES_PASSWORD` | `taskflow` | пароль БД |
| `POSTGRES_DB` | `taskflow` | имя БД |
| `DATABASE_URL` | — | URL для приложения и миграций вне Docker |
| `LOG_LEVEL` | `INFO` | уровень логирования: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `LOG_FORMAT` | `text` | формат записей: `text` или `json` |

В Compose `DATABASE_URL` для API собирается автоматически и указывает на сервис `db`.

## Запуск без Docker

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg://taskflow:taskflow@localhost:5432/taskflow
alembic upgrade head
uvicorn app.main:app --reload
```

## Логирование

Логирование настраивается переменными окружения и включается при старте приложения.

| Переменная | Значения | Что делает |
|---|---|---|
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` | минимальный уровень записей в логах |
| `LOG_FORMAT` | `text`, `json` | вид записи: читаемая строка или JSON-объект |

В коде используются все пять уровней:

| Уровень | Когда пишется | Где |
|---|---|---|
| `DEBUG` | поиск записи по id, список изменённых полей, входящий запрос с параметрами | `app/crud.py`, `app/main.py` |
| `INFO` | запуск и остановка приложения, успешное создание, обновление и удаление, ответы `2xx` | `app/main.py`, `app/crud.py` |
| `WARNING` | запись не найдена (`404`), конфликт в БД (`409`), неверные входные данные (`422`) | `app/crud.py`, `app/main.py` |
| `ERROR` | база недоступна при проверке `/health`, непредвиденная ошибка (`500`) с трассировкой | `app/main.py` |
| `CRITICAL` | неверная конфигурация при старте, база данных недоступна во время запроса | `app/config.py`, `app/main.py` |

Примеры:

```bash
LOG_LEVEL=DEBUG LOG_FORMAT=json uvicorn app.main:app --reload
docker compose up --build          # уровень берётся из .env (по умолчанию INFO)
LOG_LEVEL=DEBUG docker compose up --build
docker compose logs -f api
```

Записи уровня `DEBUG` и `INFO` не показывают содержимое запросов целиком и пароли —
только путь, параметры запроса и изменённые поля.

## Тесты, проверки стиля и CI

```bash
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+psycopg://taskflow:taskflow@localhost:5432/taskflow_test

ruff format --check .   # проверка стиля
ruff check .            # анализатор кода
mypy app                # проверка типов
pytest                  # тесты (схема тестовой БД создаётся миграциями)
```

CI (GitHub Actions, `../../.github/workflows/ci.yml`) запускается на каждый push и pull request
в `main` и `develop` и состоит из трёх джоб:

1. **Проверка стиля** — `ruff format --check`.
2. **Проверка анализатором кода** — `ruff check` и `mypy`.
3. **Проверка тестов** — `pytest` на сервисе PostgreSQL 16.

## Миграции

```bash
alembic upgrade head      # применить миграции
alembic downgrade base    # откатить все миграции
alembic upgrade head      # применить заново
```

URL подключения берётся из переменной окружения `DATABASE_URL`.

## API

Для каждого ресурса (`users`, `projects`, `labels`, `tasks`, `comments`):

| Метод | URL | Результат |
|---|---|---|
| `GET` | `/v1/{resource}` | список записей |
| `GET` | `/v1/{resource}/{id}` | одна запись |
| `POST` | `/v1/{resource}` | создание записи, `201` |
| `PATCH` | `/v1/{resource}/{id}` | частичное обновление |
| `DELETE` | `/v1/{resource}/{id}` | удаление, `204` без тела |

Дополнительно:

- `GET /health` — проверка соединения с БД, `200` (если БД недоступна — `503`);
- `GET /v1/tasks?project_id=1&status=open` — фильтр задач (также `priority`, `assignee_id`, `label_id`);
- `GET /v1/comments?task_id=1` — фильтр комментариев;
- `GET /docs` — интерактивная документация.

Ошибки: `404` — запись не найдена, `422` — неверные входные данные,
`409` — дубликат уникального значения или нарушение внешнего ключа.

Правила удаления: задачи удаляются вместе с проектом, комментарии — вместе с задачей;
при удалении исполнителя или метки поле задачи становится `NULL`;
пользователь с комментариями не удаляется (`409`).

## Примеры запросов

Создать пользователя (роль по умолчанию `operator`):

```bash
curl -X POST http://localhost:8000/v1/users \
  -H "Content-Type: application/json" \
  -d '{"email": "anna@example.com", "display_name": "Anna", "role": "admin"}'
```

```json
{"id":1,"email":"anna@example.com","display_name":"Anna","role":"admin","created_at":"2026-12-05T10:00:00.000000Z"}
```

Создать проект и задачу со ссылкой на проект и исполнителя:

```bash
curl -X POST http://localhost:8000/v1/projects \
  -H "Content-Type: application/json" \
  -d '{"name": "Сайт", "description": "Редизайн"}'

curl -X POST http://localhost:8000/v1/tasks \
  -H "Content-Type: application/json" \
  -d '{"project_id": 1, "assignee_id": 1, "title": "Сверстать главную", "priority": "high"}'
```

Добавить комментарий, изменить статус задачи, получить отфильтрованный список:

```bash
curl -X POST http://localhost:8000/v1/comments \
  -H "Content-Type: application/json" \
  -d '{"task_id": 1, "author_id": 1, "body": "Беру в работу"}'

curl -X PATCH http://localhost:8000/v1/tasks/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "done"}'

curl "http://localhost:8000/v1/tasks?project_id=1&status=done"
```

Удалить проект (его задачи и комментарии удалятся каскадом):

```bash
curl -i -X DELETE http://localhost:8000/v1/projects/1
# HTTP/1.1 204 No Content
```
