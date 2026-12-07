"""Platform settings, loaded from environment variables / `.env`."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AGENT_PLATFORM_", env_file=".env", extra="ignore")

    default_model: str = "anthropic:claude-sonnet-5-5"
    agent_models: dict[str, str] = Field(
        default_factory=dict, description="Per-agent model overrides, keyed by agent name."
    )

    mcp_config: Path | None = None
    memory_backend: str = "memory"  # "memory" or a directory path

    max_requests: int = 20
    max_total_tokens: int | None = 200_000

    logfire: bool = False

    def model_for(self, agent_name: str) -> str:
        return self.agent_models.get(agent_name, self.default_model)


@lru_cache
def get_settings() -> Settings:
    return Settings()
