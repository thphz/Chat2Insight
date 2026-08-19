from functools import lru_cache
from pathlib import Path

from dotenv import dotenv_values
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root = backend/app/core/config.py -> parents[3]
REPO_ROOT = Path(__file__).resolve().parents[3]

# Nguồn sự thật duy nhất = file .env ở repo root.
# Đọc sẵn giá trị từ .env và truyền như init kwargs để THẮNG mọi env var thật
# (tránh env var Windows cũ/khác giá trị làm hỏng secret như OPENROUTER_API_KEY).
# LOẠI TRỪ DATABASE_URL/REDIS_URL: trong Docker, docker-compose truyền giá trị riêng
# (postgres/redis service name) qua environment: — env var đó phải thắng.
# Trong Docker, compose cũng env_file:.env nên mọi giá trị khác vẫn trùng nhau.
_DOTENV_FILE = REPO_ROOT / ".env"
_COMPOSE_OVERRIDDEN = {"DATABASE_URL", "REDIS_URL"}
_DOTENV_VALUES = {
    k: v
    for k, v in dotenv_values(_DOTENV_FILE).items()
    if v is not None and v.strip() != "" and k not in _COMPOSE_OVERRIDDEN
}


class Settings(BaseSettings):
    """Ứng dụng settings, đọc từ .env (ưu tiên) / environment."""

    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- General ---
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # --- Database ---
    DATABASE_URL: str = "postgresql+psycopg://chat2insight:chat2insight@localhost:5432/chat2insight"

    # --- Redis / Celery ---
    REDIS_URL: str = "redis://localhost:6379/0"

    # --- Facebook Page ---
    PAGE_ID: str = ""
    PAGE_NAME: str = ""
    PAGE_TOKEN: str = ""
    GRAPH_API_VERSION: str = "v21.0"

    # --- LLM (OpenRouter) ---
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    LLM_MODEL: str = "deepseek/deepseek-chat-v3-0324"
    LLM_TEMPERATURE: float = 0.0
    LLM_MAX_TOKENS: int = 2048
    LLM_CACHE_TTL: int = 86400  # giây

    # --- JWT ---
    JWT_SECRET_KEY: str = "dev-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    # --- Admin ---
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "change-me"

    # --- Sync ---
    SYNC_HOURS_BACK: int = 720

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings(**_DOTENV_VALUES)
