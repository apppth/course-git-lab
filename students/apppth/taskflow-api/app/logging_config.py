import json
import logging
import logging.config
from datetime import UTC, datetime

from app.config import settings


class JsonFormatter(logging.Formatter):
    """Одна строка JSON на запись — удобно для сборки логов."""

    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            },
            ensure_ascii=False,
        )


def build_config() -> dict:
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "text": {
                "format": "%(asctime)s %(levelname)-8s %(name)s: %(message)s",
            },
            "json": {"()": JsonFormatter},
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stdout",
                "formatter": settings.log_format,
            },
        },
        "root": {
            # Уровень задаётся переменной окружения LOG_LEVEL
            "level": settings.log_level,
            "handlers": ["console"],
        },
    }


def setup_logging() -> None:
    logging.config.dictConfig(build_config())
