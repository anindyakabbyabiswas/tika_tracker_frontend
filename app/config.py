"""Settings, read from environment variables or .env (never committed)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://localhost/tika_dev"

    # Security (NFR-SEC-02, NFR-SEC-05)
    id_hash_salt: str = "dev-only-salt-change-me"
    phone_hmac_key: str = "dev-only-hmac-change-me"
    phone_fernet_key: str = ""  # generate with scripts/gen_keys.py
    jwt_secret: str = "dev-only-jwt-change-me"
    jwt_ttl_hours: int = 12

    # Demo behaviour
    demo_mode: bool = True
    demo_otp_code: str = "123456"
    run_scheduler: bool = True
    reminder_interval_seconds: int = 60
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # SMS (FR-REM-01): "log" always records to the reminder table; "twilio" also sends
    sms_provider: str = "log"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from: str = ""

    # AI providers (section 6.4). Model names are configuration, never hard-coded.
    gemini_api_key: str = ""
    gemini_answer_model: str = "gemini-3.8-flash"
    gemini_fast_model: str = "gemini-3.5-flash-lite"
    gemini_embed_model: str = "gemini-embedding-001"
    embed_dim: int = 1536
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "google/gemma-4-31b-it:free"
    ollama_url: str = "http://localhost:11434"
    ollama_vision_model: str = "qwen2.5vl:3b"
    name_reader: str = "ollama"  # ollama | tesseract | none

    # RAG
    rag_relevance_threshold: float = 0.5


@lru_cache
def get_settings() -> Settings:
    return Settings()
