from typing import Any, TypeVar

from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import Base

ModelT = TypeVar("ModelT", bound=Base)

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


def get_or_404(db: Session, model: type[ModelT], item_id: int) -> ModelT:
    item = db.get(model, item_id)
    if item is None:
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
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=known.get(constraint, "Конфликт с существующими данными"),
        ) from exc


def create_item(db: Session, model: type[ModelT], data: BaseModel) -> ModelT:
    item = model(**data.model_dump())
    db.add(item)
    commit_or_conflict(db)
    db.refresh(item)
    return item


def update_item(db: Session, item: Any, data: BaseModel) -> Any:
    # exclude_unset: обновляются только поля, реально присланные клиентом
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    commit_or_conflict(db)
    db.refresh(item)
    return item


def delete_item(db: Session, item: Any, **messages: str) -> None:
    db.delete(item)
    commit_or_conflict(db, **messages)
