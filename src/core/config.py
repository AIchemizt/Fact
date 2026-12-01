"""Core application configuration using Pydantic Settings."""

import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # DeepSeek API Configuration
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DEEPSEEK_MODEL: str = "deepseek-flash"

    # Database Configuration (SQLite default for $0 local dev)
    DATABASE_URL: str = "sqlite:///./data/fact.db"

    # Supabase Cloud Storage
    SUPABASE_URL: str = ""
    SUPABASE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "fact-vault"

    # Application Settings
    APP_NAME: str = "fact"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # Cost Tracking Thresholds (USD per million tokens for deepseek-flash)
    INPUT_COST_PER_M: float = 0.15
    OUTPUT_COST_PER_M: float = 0.60

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
