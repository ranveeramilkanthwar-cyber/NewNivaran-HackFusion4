from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    """Central configuration supporting both local laptop demo and 10M-scale cluster modes."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "NewNivaran"
    APP_ENV: str = "production"
    SCALE_MODE: str = "demo"  # "demo" | "cluster"
    ALLOW_DEMO_LOGIN: bool = False
    OFFICER_BOOTSTRAP_PASSWORD: str = ""
    OFFICER_ACCOUNT_PASSWORDS_JSON: str = ""
    CORS_ALLOWED_ORIGINS: str = ""

    # Security & Crypto (override in .env for production)
    APP_SECRET_KEY: str = "dev-newnivaran-secret-change-in-prod-32bytes"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 120
    PII_VAULT_MASTER_KEY: str = ""  # 32-byte urlsafe base64 key; derived safely if blank in demo

    # Database & Cache
    DATABASE_URL: str = f"sqlite+aiosqlite:///{(BASE_DIR / 'newnivaran.db').as_posix()}"
    REDIS_URL: str = ""
    VECTOR_DB_MODE: str = "chroma"  # "chroma" | "hybrid_local" | "qdrant"
    QDRANT_URL: str = ""

    # LLM & Voice Keys (Optional in demo - graceful offline fallback built in!)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_VISION_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_IMAGE_MATCH_THRESHOLD: int = 70
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_WHISPER_MODEL: str = "whisper-large-v3-turbo"

    # Observability (Langfuse + LangSmith)
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = "https://cloud.langfuse.com"
    LANGFUSE_PUBLIC_PROJECT_URL: str = "https://cloud.langfuse.com"
    LANGSMITH_API_KEY: str = ""
    LANGSMITH_PROJECT: str = "newnivaran-observability"
    LANGSMITH_ENDPOINT: str = "https://api.smith.langchain.com"
    LANGSMITH_PUBLIC_PROJECT_URL: str = ""

    # Webhooks & SSRF Protection
    WEBHOOK_BASE_URL: str = ""
    WEBHOOK_ALLOWED_HOSTS: str = "webhook.site,localhost,127.0.0.1,hooks.slack.com"
    WEBHOOK_HMAC_SECRET: str = "dev-webhook-hmac-secret"

    # Telegram Bot (Strict Per-User Private OTP Authentication & Notifications)
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_BOT_USERNAME: str = ""
    TELEGRAM_WEBHOOK_SECRET: str = ""
    TELEGRAM_GATEWAY_TOKEN: str = ""
    PUBLIC_BASE_URL: str = ""

    # Twilio WhatsApp Integration (Supports BOTH Sandbox Demo & Production Approved Templates)
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_API_KEY_SID: str = ""  # Optional SK... API Key SID (alternative to Auth Token for REST calls)
    TWILIO_API_KEY_SECRET: str = ""  # Optional API Key Secret paired with TWILIO_API_KEY_SID
    TWILIO_WHATSAPP_FROM: str = ""  # e.g. "whatsapp:+14155238886" (Sandbox) or approved sender
    TWILIO_WHATSAPP_MODE: str = "sandbox"  # "sandbox" | "production"
    TWILIO_WHATSAPP_SANDBOX_JOIN_CODE: str = ""  # e.g. "join word-word"
    TWILIO_WHATSAPP_OTP_CONTENT_SID: str = ""  # Approved Meta template SID for production OTP
    TWILIO_WHATSAPP_STATUS_CONTENT_SID: str = ""  # Approved Meta template SID for production status updates
    TWILIO_WHATSAPP_VALIDATE_SIGNATURE: bool = True
    TWILIO_MEDIA_TOKEN_TTL_SECONDS: int = 3600

    # Paths to configured district civic CSV assets
    DATASET_DIR: Path = WORKSPACE_ROOT
    FRONTEND_DIR: Path = (
        WORKSPACE_ROOT / "Frontend" / "stitch_newnivaran_ai_grievance_redressal"
        if (WORKSPACE_ROOT / "Frontend" / "stitch_newnivaran_ai_grievance_redressal").exists()
        else WORKSPACE_ROOT / "stitch_newnivaran_ai_grievance_redressal"
    )
    CATEGORIES_CSV: Path = (
        WORKSPACE_ROOT / "Other_Files" / "datasets" / "grievance_category_master.csv"
        if (WORKSPACE_ROOT / "Other_Files" / "datasets" / "grievance_category_master.csv").exists()
        else (
            WORKSPACE_ROOT / "grievance_category_master.csv"
            if (WORKSPACE_ROOT / "grievance_category_master.csv").exists()
            else WORKSPACE_ROOT / "other" / "grievance_category_master.csv"
        )
    )
    DEPARTMENTS_CSV: Path = (
        WORKSPACE_ROOT / "Other_Files" / "datasets" / "department_directory.csv"
        if (WORKSPACE_ROOT / "Other_Files" / "datasets" / "department_directory.csv").exists()
        else (
            WORKSPACE_ROOT / "department_directory.csv"
            if (WORKSPACE_ROOT / "department_directory.csv").exists()
            else WORKSPACE_ROOT / "other" / "department_directory.csv"
        )
    )
    HISTORY_CSV: Path = (
        WORKSPACE_ROOT / "Other_Files" / "datasets" / "mock_grievance_history.csv"
        if (WORKSPACE_ROOT / "Other_Files" / "datasets" / "mock_grievance_history.csv").exists()
        else (
            WORKSPACE_ROOT / "mock_grievance_history.csv"
            if (WORKSPACE_ROOT / "mock_grievance_history.csv").exists()
            else WORKSPACE_ROOT / "other" / "mock_grievance_history.csv"
        )
    )
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    MODEL_ARTIFACT_DIR: Path = BASE_DIR / "artifacts"
    CHROMA_DIR: Path = BASE_DIR / "artifacts" / "chroma_db"

    # Policy Thresholds (Deterministic Master Gate)
    POLICY_CONFIDENCE_THRESHOLD: float = 0.78
    DUPLICATE_SIMILARITY_THRESHOLD: float = 0.58
    DUPLICATE_WINDOW_HOURS: int = 72
    SLA_ALERT_RISK_THRESHOLD: float = 0.65

    # Rate Limiting & High-Scale Backpressure (10M Concurrent Architecture)
    RATE_LIMIT_PER_MINUTE: int = 600
    RATE_LIMIT_MAX_BUCKETS: int = 100000
    CACHE_MAX_ITEMS: int = 50000
    ARGON2_MAX_CONCURRENT: int = 2
    MAX_CONCURRENT_PIPELINES: int = 64
    MAX_SSE_SUBSCRIBERS: int = 20000
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 40

    @property
    def allowed_webhook_hosts_list(self) -> List[str]:
        return [h.strip().lower() for h in self.WEBHOOK_ALLOWED_HOSTS.split(",") if h.strip()]

    @property
    def resolved_vault_key(self) -> bytes:
        """Returns exact 32-byte AES-256 key, deriving deterministically in local demo if unset."""
        if self.PII_VAULT_MASTER_KEY:
            raw = base64.urlsafe_b64decode(self.PII_VAULT_MASTER_KEY.encode())
            if len(raw) == 32:
                return raw
        return hashlib.sha256(self.APP_SECRET_KEY.encode("utf-8")).digest()


settings = Settings()
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
settings.MODEL_ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
