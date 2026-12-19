from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    PROJECT_NAME: str = "GoldenHour"
    PROJECT_DESCRIPTION: str = (
        "AI-Powered UPI Fraud Reporting and Emergency Assistance Platform"
    )
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = Field(default="development", env="ENVIRONMENT")
    DEBUG: bool = Field(default=True, env="DEBUG")

    # CORS configuration
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:8001",
        "http://127.0.0.1:8001",
    ]

    # Anthropic / Claude API
    ANTHROPIC_API_KEY: Optional[str] = Field(default=None, env="ANTHROPIC_API_KEY")
    ANTHROPIC_MODEL: str = Field(
        default="claude-3-5-sonnet-20241022", env="ANTHROPIC_MODEL"
    )

    # Supabase configuration
    SUPABASE_URL: Optional[str] = Field(default=None, env="SUPABASE_URL")
    SUPABASE_KEY: Optional[str] = Field(default=None, env="SUPABASE_KEY")
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = Field(
        default=None, env="SUPABASE_SERVICE_ROLE_KEY"
    )
    SUPABASE_BUCKET_EVIDENCE: str = Field(
        default="evidence-vault", env="SUPABASE_BUCKET_EVIDENCE"
    )
    # Optional server-side DDL migration credentials (never expose to frontend or Git)
    SUPABASE_ACCESS_TOKEN: Optional[str] = Field(
        default=None, env="SUPABASE_ACCESS_TOKEN"
    )
    SUPABASE_DB_URL: Optional[str] = Field(
        default=None, env="SUPABASE_DB_URL"
    )
    DATABASE_URL: Optional[str] = Field(
        default=None, env="DATABASE_URL"
    )
    AUTO_APPLY_MIGRATIONS: bool = Field(
        default=False, env="AUTO_APPLY_MIGRATIONS"
    )

    # File uploads & storage
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 15
    ALLOWED_EXTENSIONS: List[str] = ["jpg", "jpeg", "png", "webp", "pdf"]

    # R4 Rate Limiting Configuration (sliding window per client/user)
    RATE_LIMIT_ENABLED: bool = Field(default=True, env="RATE_LIMIT_ENABLED")
    RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, env="RATE_LIMIT_WINDOW_SECONDS")
    RATE_LIMIT_LOGIN_MAX: int = Field(default=10, env="RATE_LIMIT_LOGIN_MAX")
    RATE_LIMIT_REGISTER_MAX: int = Field(default=5, env="RATE_LIMIT_REGISTER_MAX")
    RATE_LIMIT_PASSWORD_RESET_MAX: int = Field(default=5, env="RATE_LIMIT_PASSWORD_RESET_MAX")
    RATE_LIMIT_UPLOAD_MAX: int = Field(default=20, env="RATE_LIMIT_UPLOAD_MAX")
    RATE_LIMIT_EXTRACTION_MAX: int = Field(default=20, env="RATE_LIMIT_EXTRACTION_MAX")
    RATE_LIMIT_COMPLAINT_MAX: int = Field(default=15, env="RATE_LIMIT_COMPLAINT_MAX")
    RATE_LIMIT_WRITE_MAX: int = Field(default=30, env="RATE_LIMIT_WRITE_MAX")

    # R2 Guided Action SLA & Reminder Delivery (Optional SMTP / Webhook)
    STEP_REMINDER_MINUTES: int = Field(default=30, env="STEP_REMINDER_MINUTES")
    REMINDER_CHECK_INTERVAL_SECONDS: int = Field(default=30, env="REMINDER_CHECK_INTERVAL_SECONDS")
    SMTP_HOST: Optional[str] = Field(default=None, env="SMTP_HOST")
    SMTP_PORT: int = Field(default=587, env="SMTP_PORT")
    SMTP_USER: Optional[str] = Field(default=None, env="SMTP_USER")
    SMTP_PASSWORD: Optional[str] = Field(default=None, env="SMTP_PASSWORD")
    SMTP_FROM_EMAIL: Optional[str] = Field(default=None, env="SMTP_FROM_EMAIL")
    REMINDER_WEBHOOK_URL: Optional[str] = Field(default=None, env="REMINDER_WEBHOOK_URL")

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    # Security & Compliance Safeguards
    # GoldenHour never stores sensitive credentials
    FORBIDDEN_KEYWORDS: List[str] = [
        "upi pin",
        "mpin",
        "atm pin",
        "cvv",
        "otp",
        "one time password",
        "netbanking password",
    ]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


settings = Settings()
