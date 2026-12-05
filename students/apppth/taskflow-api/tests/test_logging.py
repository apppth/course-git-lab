import logging
import os
import subprocess
import sys

import pytest
from app.database import get_db
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from conftest import TestingSession


@pytest.fixture(name="log")
def log_fixture(caplog):
    caplog.set_level(logging.DEBUG)
    return caplog


def messages(log, levelname, logger="app"):
    return [
        r.getMessage()
        for r in log.records
        if r.levelname == levelname and r.name.startswith(logger)
    ]


def test_debug_logs_search_and_changes(log, client, user):
    client.patch(f"/v1/users/{user['id']}", json={"display_name": "Новое имя"})

    assert any("Поиск User id=1" in m for m in messages(log, "DEBUG", "app.crud"))
    assert any("{'display_name': 'Новое имя'}" in m for m in messages(log, "DEBUG", "app.crud"))
    assert any("PATCH /v1/users/1" in m for m in messages(log, "DEBUG", "app.request"))


def test_info_logs_create_update_delete(log, client):
    created = client.post("/v1/projects", json={"name": "Сайт"}).json()
    client.patch(f"/v1/projects/{created['id']}", json={"name": "Портал"})
    client.delete(f"/v1/projects/{created['id']}")

    assert "Создан Project id=1" in messages(log, "INFO")
    assert "Обновлён Project id=1" in messages(log, "INFO")
    assert "Удалён Project id=1" in messages(log, "INFO")


def test_warning_logs_not_found(log, client):
    client.get("/v1/users/999")

    assert "User id=999 не найден: 404" in messages(log, "WARNING")


def test_warning_logs_conflict(log, client, user):
    client.post("/v1/users", json={"email": user["email"], "display_name": "Copy"})

    assert any("uq_users_email" in m for m in messages(log, "WARNING"))


def test_warning_logs_validation_error(log, client):
    client.post("/v1/users", json={"email": "nope", "display_name": "X"})

    assert any("Неверные входные данные" in m for m in messages(log, "WARNING"))


def test_error_logs_health_when_database_is_down(log, monkeypatch):
    def broken_execute(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("down"))

    session = TestingSession()
    monkeypatch.setattr(session, "execute", broken_execute)
    app.dependency_overrides[get_db] = lambda: session
    try:
        with TestClient(app) as test_client:
            assert test_client.get("/health").status_code == 503
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert any("база данных недоступна" in m for m in messages(log, "ERROR"))


def test_critical_logs_when_database_is_unreachable(log, monkeypatch):
    def broken(*args, **kwargs):
        raise OperationalError("SELECT", {}, Exception("connection refused"))

    session = TestingSession()
    monkeypatch.setattr(session, "get", broken)
    app.dependency_overrides[get_db] = lambda: session
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            resp = test_client.get("/v1/users/1")
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert resp.status_code == 500
    assert any("База данных недоступна" in m for m in messages(log, "CRITICAL"))


def test_error_logs_unexpected_exception(log, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("что-то сломалось")

    session = TestingSession()
    monkeypatch.setattr(session, "get", broken)
    app.dependency_overrides[get_db] = lambda: session
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            resp = test_client.get("/v1/users/1")
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert resp.status_code == 500
    assert any("Внутренняя ошибка" in m for m in messages(log, "ERROR"))
    unexpected = [
        r for r in log.records if r.levelname == "ERROR" and "Внутренняя ошибка" in r.getMessage()
    ]
    assert unexpected[0].exc_info is not None


def test_log_level_comes_from_env(monkeypatch):
    from app.config import Settings

    monkeypatch.delenv("LOG_LEVEL")
    assert Settings(_env_file=None).log_level == "INFO"

    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    assert Settings(_env_file=None).log_level == "WARNING"
    assert Settings(_env_file=None, log_format="json").log_format == "json"

    with pytest.raises(ValueError):
        Settings(_env_file=None, log_level="VERBOSE")
    with pytest.raises(ValueError):
        Settings(_env_file=None, log_format="xml")


def test_invalid_log_level_is_logged_as_critical():
    # Приложение запускается в отдельном процессе, как на настоящем старте
    env = {**os.environ, "LOG_LEVEL": "VERBOSE"}
    result = subprocess.run(
        [sys.executable, "-c", "import app.config"], env=env, capture_output=True, text=True
    )

    assert result.returncode != 0
    assert "CRITICAL" in result.stderr
    assert "Ошибка конфигурации" in result.stderr


def test_json_format_outputs_one_object_per_line(capsys, monkeypatch):
    import json

    from app.logging_config import JsonFormatter

    monkeypatch.setattr("app.logging_config.settings.log_format", "json")
    record = logging.LogRecord("app.test", logging.ERROR, __file__, 1, "сообщение %s", ("x",), None)
    line = JsonFormatter().format(record)
    entry = json.loads(line)

    assert entry["level"] == "ERROR"
    assert entry["message"] == "сообщение x"
    assert "timestamp" in entry
