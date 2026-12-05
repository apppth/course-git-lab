import os

# Настройки должны быть заданы до импорта приложения
os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://taskflow:taskflow@localhost:5432/taskflow_test"
)
os.environ.setdefault("LOG_LEVEL", "DEBUG")

import pytest
from alembic import command
from alembic.config import Config
from app.database import engine, get_db
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def apply_migrations():
    """Схема тестовой базы создаётся только миграциями."""
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    with engine.begin() as conn:
        conn.execute(
            text("TRUNCATE comments, tasks, labels, projects, users RESTART IDENTITY CASCADE")
        )


@pytest.fixture
def db():
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def user(client):
    return client.post(
        "/v1/users", json={"email": "anna@example.com", "display_name": "Anna"}
    ).json()


@pytest.fixture
def project(client):
    return client.post("/v1/projects", json={"name": "Сайт"}).json()


@pytest.fixture
def task(client, project, user):
    return client.post(
        "/v1/tasks",
        json={"project_id": project["id"], "assignee_id": user["id"], "title": "Главная"},
    ).json()


@pytest.fixture
def comment(client, task, user):
    return client.post(
        "/v1/comments",
        json={"task_id": task["id"], "author_id": user["id"], "body": "Беру в работу"},
    ).json()
