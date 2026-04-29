"""
Application configuration using pydantic-settings.
All settings are loaded from environment variables / .env file.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    APP_NAME: str = "NSE Sentiment Platform"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./nse_sentiment.db"

    # OpenRouter LLM
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL: str = "mistralai/mistral-7b-instruct:free"

    # Apify
    APIFY_TOKEN: str = ""

    # Vector DB
    VECTOR_DB_TYPE: str = "faiss"  # faiss or chroma
    VECTOR_DB_PATH: str = "./vector_store"

    # Embedding model (local, no API needed)
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    # Scheduling intervals (in hours)
    YOUTUBE_REFRESH_INTERVAL_HOURS: int = 6
    DEALS_REFRESH_INTERVAL_HOURS: int = 2

    # RAG settings
    CHUNK_SIZE: int = 600
    CHUNK_OVERLAP: int = 100
    TOP_K_RETRIEVAL: int = 5

    # NSE data
    NSE_DATA_PROVIDER: str = "jugaad"  # jugaad or nsepy


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
