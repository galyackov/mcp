"""Load MCP servers as PydanticAI toolsets.

The config file uses the Claude Desktop / Cursor `mcpServers` JSON shape (see
`config/mcp_servers.example.json`). Each server becomes an `MCPToolset`, prefixed with the
server name so tool names never collide.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic_ai.mcp import load_mcp_toolsets
from pydantic_ai.toolsets import AbstractToolset


def load_toolsets(config_path: Path | None) -> list[AbstractToolset[Any]]:
    if config_path is None:
        return []
    return load_mcp_toolsets(config_path)
