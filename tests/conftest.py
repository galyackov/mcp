import pytest
from pydantic_ai import models

from agent_platform.config import Settings
from agent_platform.core.runtime import AgentRuntime
from agent_platform.memory.store import InMemoryStore

# Fail loudly if any test tries to call a real LLM provider.
models.ALLOW_MODEL_REQUESTS = False


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, default_model="test", mcp_config=None, logfire=False)


@pytest.fixture
async def runtime(settings: Settings):
    async with AgentRuntime(settings, store=InMemoryStore()) as rt:
        yield rt
