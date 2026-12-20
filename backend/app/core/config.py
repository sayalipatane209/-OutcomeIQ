from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    APP_NAME: str = "OutcomeIQ"
    APP_ENV: str = "development"
    ENABLE_DEMO_ACCOUNTS: bool = True
    DEMO_PASSWORD: str = "OutcomeIQ@2026"

    JWT_SECRET: str = "outcomeiq-local-dev-jwt-secret-key-2026-change-in-prod-64chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = "postgresql+psycopg://outcomeiq:outcomeiq_dev@127.0.0.1:5433/outcomeiq"

    R_ENGINE_URL: str = "http://127.0.0.1:8001"
    R_ENGINE_TIMEOUT_SECONDS: int = 60

    TESSERACT_CMD: str = ""

    STORAGE_MODE: str = "local"
    LOCAL_STORAGE_ROOT: str = str(ROOT_DIR / "storage")

    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "outcomeiq-private"

    OPENAI_API_KEY: str = ""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"

    @property
    def demo_accounts_allowed(self) -> bool:
        return self.ENABLE_DEMO_ACCOUNTS and not self.is_production

    @property
    def supabase_configured(self) -> bool:
        return bool(self.SUPABASE_URL.strip() and self.SUPABASE_SERVICE_ROLE_KEY.strip())

    @property
    def storage_root_path(self) -> Path:
        p = Path(self.LOCAL_STORAGE_ROOT)
        if not p.is_absolute():
            p = (ROOT_DIR / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache()
def get_settings() -> Settings:
    return Settings()
