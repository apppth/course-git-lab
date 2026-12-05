import logging
import sys
from typing import Literal

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Формат: postgresql+psycopg://user:password@host:port/dbname
    database_url: str = "postgresql+psycopg://taskflow:taskflow@localhost:5432/taskflow"

    # Уровень логирования: DEBUG, INFO, WARNING, ERROR или CRITICAL
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    # Формат записей: text (читаемая строка) или json (по объекту на строку)
    log_format: Literal["text", "json"] = "text"


try:
    settings = Settings()
except ValidationError as exc:
    # Без корректной конфигурации приложение бесполезно
    logging.basicConfig(stream=sys.stderr, level="CRITICAL")
    logging.getLogger("app").critical("Ошибка конфигурации, приложение не запущено: %s", exc)
    raise
