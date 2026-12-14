from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All config comes from environment variables (or a .env file)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Citadel API"
    environment: str = "local"
    # The app connects as a limited role, so row-level security applies to it.
    database_url: str = "postgresql+asyncpg://citadel_app:citadel_app@localhost:5433/citadel"
    # Migrations connect as the owner role, which can create tables and policies.
    database_admin_url: str = "postgresql+asyncpg://citadel:citadel@localhost:5433/citadel"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: list[str] = ["http://localhost:3000"]

    # Auth. Set a long random JWT_SECRET in production.
    jwt_secret: str = "dev-only-secret-change-me-in-production-0123456789"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 24
    remember_me_days: int = 30
    session_cookie_name: str = "citadel_session"
    cookie_secure: bool = False  # True in production (HTTPS only)

    # Ingestion. Uploaded files live here, shared by the API and the worker.
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 25
    # A free local embedding model (MIT licence). Downloads once, about 67 MB.
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384


@lru_cache
def get_settings() -> Settings:
    return Settings()
