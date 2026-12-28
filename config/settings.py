"""Typed application settings loaded from environment / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM provider (`groq` default for zero-card free tier, or `gemini`)
    llm_provider: str = "groq"

    # Groq API (Free Tier, OpenAI-compatible)
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"

    # Gemini API (optional alternative if free tier is active on project)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Serper.dev (Google Search JSON)
    serper_api_key: str = ""
    serper_gl: str = "in"
    serper_hl: str = "en"
    serper_num_results: int = Field(default=10, ge=1, le=20)

    # Langfuse (active from Week 2; safe no-op if unset)
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # Public test site
    site_base_url: str = "https://citeme.pavanpyadav48.workers.dev"

    # Registry backend (`aws`, `local`, or `gcp`)
    registry_backend: str = "local"
    aws_region: str = "ap-southeast-2"
    aws_registry_id: str = ""
    gcp_project_id: str = ""
    gcp_region: str = "asia-south1"

    # Safety & orchestrator caps
    max_retries: int = Field(default=2, ge=0, le=5)
    max_cost_per_page_usd: float = Field(default=0.10, gt=0)

    # Standard paths
    data_dir: Path = PROJECT_ROOT / "data"
    site_dir: Path = PROJECT_ROOT / "site"
    prompts_dir: Path = PROJECT_ROOT / "prompts"
    experiment_runs_dir: Path = PROJECT_ROOT / "experiment" / "runs"
    experiment_config_path: Path = PROJECT_ROOT / "config" / "experiment.yaml"

    @property
    def langfuse_configured(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
