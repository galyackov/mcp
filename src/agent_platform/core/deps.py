"""Dependencies injected into every agent run via `RunContext.deps`.

Tools, instructions and output validators read shared resources from here instead of
globals, which keeps agents testable (swap the http client, store, etc. in tests).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import httpx

from agent_platform.config import Settings

if TYPE_CHECKING:
    from agent_platform.core.runtime import AgentRuntime


@dataclass
class AgentDeps:
    settings: Settings
    http: httpx.AsyncClient
    runtime: AgentRuntime
    session_id: str
    user_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
