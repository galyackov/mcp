"""Tools that reach the network through the shared HTTP client in deps."""

from __future__ import annotations

import httpx
from pydantic_ai import FunctionToolset, ModelRetry, RunContext

from agent_platform.core.deps import AgentDeps

web_toolset: FunctionToolset[AgentDeps] = FunctionToolset(id="web")

MAX_CHARS = 20_000


@web_toolset.tool
async def fetch_url(ctx: RunContext[AgentDeps], url: str) -> str:
    """Fetch a web page and return its text (truncated).

    Args:
        url: Absolute http(s) URL.
    """
    if not url.startswith(("http://", "https://")):
        raise ModelRetry("url must start with http:// or https://")
    try:
        resp = await ctx.deps.http.get(url)
        resp.raise_for_status()
    except httpx.HTTPError as e:
        raise ModelRetry(f"Request failed: {e}") from e
    return resp.text[:MAX_CHARS]
