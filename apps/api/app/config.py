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
    # A free embedding model (MIT licence), served by its own embeddings service.
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    embeddings_url: str = "http://localhost:8080"
    # How many chunks to send per request. TEI's own limit is 32 by default.
    embedding_batch_size: int = 32
    # A stuck service must not hang anything forever. Ingestion runs in the
    # background and can wait; a search has a person waiting, so it gives up sooner.
    embedding_timeout_seconds: float = 30.0
    embedding_query_timeout_seconds: float = 5.0
    # An optional second model that reorders the top search results. Unset means off.
    reranker_url: str | None = None
    reranker_timeout_seconds: float = 5.0
    # The language model that writes answers. "ollama" runs locally (free and
    # private, slow on CPU); a hosted provider can be switched on later.
    llm_provider: str = "ollama"
    llm_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:3b"
    # How long to wait for the next piece of an answer. On CPU the first words
    # can take a while, so this is generous; a hung model still gets cut off.
    llm_timeout_seconds: float = 120.0
    llm_max_tokens: int = 600
    # The model's working memory for one question: instructions + sources +
    # question + answer. Ollama silently drops the start of anything longer,
    # so we set it ourselves and keep every prompt inside it.
    llm_context_tokens: int = 4096
    # How many passages go to the model. On a laptop CPU each 400-token passage
    # costs about 8 seconds of reading before the first word.
    answer_sources: int = 4


@lru_cache
def get_settings() -> Settings:
    return Settings()
