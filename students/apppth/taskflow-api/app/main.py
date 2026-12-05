import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.logging_config import setup_logging
from app.routers import comments, labels, projects, tasks, users
from app.schemas import HealthStatus

setup_logging()
log = logging.getLogger(__name__)

request_log = logging.getLogger("app.request")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    log.info(
        "TaskFlow API запускается: log_level=%s log_format=%s",
        settings.log_level,
        settings.log_format,
    )
    yield
    log.info("TaskFlow API остановлен")


app = FastAPI(
    title="TaskFlow API",
    description="REST API для управления задачами команды",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(users.router)
app.include_router(projects.router)
app.include_router(labels.router)
app.include_router(tasks.router)
app.include_router(comments.router)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    query = str(request.query_params) if request.query_params else "-"
    request_log.debug("%s %s?%s от %s", request.method, request.url.path, query, request.client)
    response = await call_next(request)
    if response.status_code < 400:
        request_log.info("%s %s -> %s", request.method, request.url.path, response.status_code)
    # Ответы с ошибкой (4xx, 5xx) логируются там, где известна причина
    return response


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    log.warning("Неверные входные данные %s %s: %s", request.method, request.url.path, exc.errors())
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": jsonable_encoder(exc.errors())},
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    # База недоступна — приложение не может работать, это критично
    if isinstance(exc, OperationalError):
        log.critical("База данных недоступна при %s %s: %s", request.method, request.url.path, exc)
    else:
        log.exception("Внутренняя ошибка при %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Внутренняя ошибка сервера"},
    )


@app.get("/health", response_model=HealthStatus, tags=["service"])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        log.error("Проверка /health не прошла: база данных недоступна (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="База данных недоступна",
        ) from exc
    return {"status": "ok"}
