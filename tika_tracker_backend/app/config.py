"""Settings, read from environment variables or .env (never committed)."""
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_SECRETS = ("id_hash_salt", "phone_hmac_key", "phone_fernet_key", "jwt_secret")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://localhost/tika_dev"

    # Security (NFR-SEC-02, NFR-SEC-05)
    # No defaults: generate with scripts/gen_keys.py. Empty or placeholder values stop the app (NFR-SEC-05).
    id_hash_salt: str = ""
    phone_hmac_key: str = ""
    phone_fernet_key: str = ""
    jwt_secret: str = ""
    jwt_ttl_hours: int = 12

    # Demo behaviour
    demo_mode: bool = False   # fail closed: only an explicit DEMO_MODE=true turns the demo helpers on
    demo_otp_code: str = "123456"
    # Password of the seeded synthetic demo accounts (SRS FR-ACC-06). Shown on sign-in pages only in demo mode.
    demo_password: str = "Tika@2026"
    run_scheduler: bool = True
    reminder_interval_seconds: int = 60
    reminder_hours: str = "8-21"  # Dhaka hours for before-dose SMS; missed-dose and escalation alerts go any time
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # SMS (FR-REM-01): "log" always records to the reminder table; "twilio" also sends
    sms_provider: str = "log"
    sms_cost_bdt: float = 0.35  # estimate per SMS for the admin overview; set to your gateway's rate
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

    # Phone-to-NID check for taking over a record (services.nid_registry): demo | none.
    # "demo" reads synthetic hashed pairs; a real government verification service plugs in here later.
    nid_registry: str = "demo"

    # RAG
    rag_relevance_threshold: float = 0.5
    # Ask Tika emergency card (FR-AST-04). Bangladesh: 999 national emergency; 16263 Shastho Batayon health line.
    emergency_number: str = "999"
    health_helpline: str = "16263"

    @field_validator(*_SECRETS)
    @classmethod
    def _real_secret(cls, v: str, info) -> str:
        if len(v) < 16 or v.startswith(("dev-only", "change-me")):
            raise ValueError(f"{info.field_name.upper()} is missing or a placeholder: run `python -m scripts.gen_keys` "
                             "and put the values in .env (see docs/LOCAL_SETUP.md)")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
