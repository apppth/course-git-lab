import re
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_PATTERN = r"[^@\s]+@[^@\s]+\.[^@\s]+"
COLOR_PATTERN = r"^#[0-9A-Fa-f]{6}$"


class Role(StrEnum):
    operator = "operator"
    admin = "admin"


class TaskStatus(StrEnum):
    open = "open"
    in_progress = "in_progress"
    done = "done"


class TaskPriority(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class Schema(BaseModel):
    # Неизвестные поля от клиента отвергаются (422), а не игнорируются
    model_config = ConfigDict(extra="forbid")


def check_email(value: str) -> str:
    if not re.fullmatch(EMAIL_PATTERN, value):
        raise ValueError("некорректный email")
    return value


def check_body(value: str) -> str:
    if not value.strip():
        raise ValueError("Комментарий не может состоять из пробелов")
    return value


# --- Users ---

Email = Annotated[str, Field(min_length=3, max_length=255)]
DisplayName = Annotated[str, Field(min_length=1, max_length=255)]


class UserCreate(Schema):
    email: Email
    display_name: DisplayName
    role: Role = Role.operator

    _valid_email = field_validator("email")(check_email)


class UserUpdate(Schema):
    email: Email | None = None
    display_name: DisplayName | None = None
    role: Role | None = None

    _valid_email = field_validator("email")(check_email)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    role: Role
    created_at: datetime


# --- Projects ---

Name200 = Annotated[str, Field(min_length=1, max_length=200)]


class ProjectCreate(Schema):
    name: Name200
    description: str | None = None


class ProjectUpdate(Schema):
    name: Name200 | None = None
    description: str | None = None


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    created_at: datetime


# --- Labels ---

LabelName = Annotated[str, Field(min_length=1, max_length=64)]
LabelColor = Annotated[str, Field(pattern=COLOR_PATTERN)]


class LabelCreate(Schema):
    name: LabelName
    color: LabelColor = "#6b7280"


class LabelUpdate(Schema):
    name: LabelName | None = None
    color: LabelColor | None = None


class LabelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color: str


# --- Tasks ---


class TaskCreate(Schema):
    project_id: int
    assignee_id: int | None = None
    label_id: int | None = None
    title: Name200
    description: str | None = None
    status: TaskStatus = TaskStatus.open
    priority: TaskPriority = TaskPriority.medium


class TaskUpdate(Schema):
    project_id: int | None = None
    assignee_id: int | None = None
    label_id: int | None = None
    title: Name200 | None = None
    description: str | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    assignee_id: int | None
    label_id: int | None
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    created_at: datetime
    updated_at: datetime


# --- Comments ---


class CommentCreate(Schema):
    task_id: int
    author_id: int
    body: str

    _valid_body = field_validator("body")(check_body)


class CommentUpdate(Schema):
    task_id: int | None = None
    author_id: int | None = None
    body: str | None = None

    @field_validator("body")
    @classmethod
    def _valid_body(cls, value: str | None) -> str | None:
        if value is not None:
            check_body(value)
        return value


class CommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    author_id: int
    body: str
    created_at: datetime


class HealthStatus(BaseModel):
    status: str
