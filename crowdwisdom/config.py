"""
config.py – loads all environment variables via pydantic-settings.

Fix 3 (verify):
  • OPENROUTER_BASE_URL is set to https://openrouter.ai/api/v1 (not api.openai.com)
  • OPENROUTER_API_KEY is used by all agents (chat_agent, youtube_agent)
  • OPENROUTER_MODEL defaults to a free model
  • HTTP-Referer header "https://crowdwisdomtrading.com" is added in every agent
    that calls OpenRouter (see agents/chat_agent.py, agents/youtube_agent.py)
"""
from pydantic_settings import BaseSettings
from pydantic import ConfigDict


class Settings(BaseSettings):
    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── OpenRouter LLM (Fix 3) ────────────────────────────────────────────────
    OPENROUTER_API_KEY: str = ""
    # Base URL is ALWAYS OpenRouter — never api.openai.com
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    # Free model options:
    #   meta-llama/llama-3.1-8b-instruct:free
    #   mistralai/mistral-7b-instruct:free
    OPENROUTER_MODEL: str = "meta-llama/llama-3.1-8b-instruct:free"
    # Required HTTP header for every OpenRouter call
    OPENROUTER_REFERER: str = "https://crowdwisdomtrading.com"

    # ── Apify ─────────────────────────────────────────────────────────────────
    APIFY_API_TOKEN: str = ""

    # ── NSE credentials (jugaad-data) ─────────────────────────────────────────
    NSE_USERNAME: str = ""
    NSE_PASSWORD: str = ""

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite:///./crowdwisdom.db"

    # ── ChromaDB ──────────────────────────────────────────────────────────────
    CHROMA_DB_DIR: str = "./chroma_db"

    # ── Logging ───────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"


settings = Settings()
