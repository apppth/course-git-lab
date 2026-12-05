from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Формат: postgresql+psycopg://user:password@host:port/dbname
    database_url: str = "postgresql+psycopg://taskflow:taskflow@localhost:5432/taskflow"


settings = Settings()
