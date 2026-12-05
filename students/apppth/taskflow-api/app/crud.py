import logging
from typing import Any, Protocol

from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)


class Identified(Protocol):
    id: int


# Понятные тексты ошибок по имени нарушенного ограничения БД
DEFAULT_CONFLICTS: dict[str, str] = {
    "uq_users_email": "Пользователь с таким email уже существует",
    "uq_labels_name": "Метка с таким именем уже существует",
    "fk_tasks_project_id_projects": "Проект с таким id не существует",
    "fk_tasks_assignee_id_users": "Исполнитель с таким id не существует",
    "fk_tasks_label_id_labels": "Метка с таким id не существует",
    "fk_comments_task_id_tasks": "Задача с таким id не существует",
    "fk_comments_author_id_users": "Автор с таким id не существует",
}


def get_or_404[M: Identified](db: Session, model: type[M], item_id: int) -> M:
    log.debug("Поиск %s id=%s", model.__name__, item_id)
    item = db.get(model, item_id)
    if item is None:
        log.warning("%s id=%s не найден: 404", model.__name__, item_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{model.__name__} с id={item_id} не найден",
        )
    return item


def commit_or_conflict(db: Session, **messages: str) -> None:
    """Фиксирует изменения; конфликт в БД превращает в 409 вместо 500."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        known = {**DEFAULT_CONFLICTS, **messages}
        detail = known.get(constraint or "", "Конфликт с существующими данными")
        log.warning("Конфликт в БД (%s): 409 %s", constraint or "неизвестное ограничение", detail)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        ) from exc


def create_item[M: Identified](db: Session, model: type[M], data: BaseModel) -> M:
    log.debug("Создание %s: %s", model.__name__, data)
    item = model(**data.model_dump())
    db.add(item)
    commit_or_conflict(db)
    db.refresh(item)
    log.info("Создан %s id=%s", model.__name__, item.id)
    return item


def update_item(db: Session, item: Any, data: BaseModel) -> Any:
    # exclude_unset: обновляются только поля, реально присланные клиентом
    changes = data.model_dump(exclude_unset=True)
    log.debug("Обновление %s id=%s: %s", type(item).__name__, item.id, changes)
    for field, value in changes.items():
        setattr(item, field, value)
    commit_or_conflict(db)
    db.refresh(item)
    log.info("Обновлён %s id=%s", type(item).__name__, item.id)
    return item


def delete_item(db: Session, item: Any, **messages: str) -> None:
    log.debug("Удаление %s id=%s", type(item).__name__, item.id)
    db.delete(item)
    commit_or_conflict(db, **messages)
    log.info("Удалён %s id=%s", type(item).__name__, item.id)
