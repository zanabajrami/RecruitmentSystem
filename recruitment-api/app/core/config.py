from typing import List, Union
from pydantic import AnyHttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Application Metadata
    PROJECT_NAME: str = "Recruitment API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    # Security & JWT Configuration
    SECRET_KEY: str = "change-this-secret-key-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hrs
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # AI Agent Configuration
    AI_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # Supabase PostgreSQL for LangGraph agent memory
    SUPABASE_DB_URL: str = ""

    # CORS Configuration
    # Allows requests from specified origins or fallback to local origins
    BACKEND_CORS_ORIGINS: List[Union[str, AnyHttpUrl]] = [
        "http://localhost:3000",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8000",
    ]

    # Database Connection
    # Fallback to local SQLite database if not configured in .env
    DATABASE_URL: str = "sqlite:///./recruitment.db"

    # Redis Configuration
    # Used for Celery asynchronous background tasks
    REDIS_URL: str = "redis://localhost:6379/0"

    # Pydantic Settings Configuration
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        # Ignores unknown environment variables in .env without raising validation errors
        extra="ignore",
    )


settings = Settings()