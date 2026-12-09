from functools import lru_cache
from pathlib import Path
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MediStock AI"
    app_env: str = "development"
    data_mode: str = "mock"
    auth_secret: str = "medistock-dev-session-secret-change-in-prod"
    session_ttl_hours: int = 24
    persistence_file: str = str(BASE_DIR / "data" / "db_state.json")
    frontend_dist_dir: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://[::1]:5173"

    risk_critical_days: int = 3
    risk_high_days: int = 7
    risk_medium_days: int = 14
    min_history_days: int = 7

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = "https://api.openai.com/v1"
    gemini_api_key: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def resolve_frontend_dist(self) -> Optional[Path]:
        candidates = []
        if self.frontend_dist_dir.strip():
            candidates.append(Path(self.frontend_dist_dir.strip()))
        # Container path (/app/static) and local monorepo path (../frontend/dist)
        candidates.append(BASE_DIR / "static")
        candidates.append(BASE_DIR.parent / "frontend" / "dist")
        for cand in candidates:
            if cand.is_dir() and (cand / "index.html").is_file():
                return cand.resolve()
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
