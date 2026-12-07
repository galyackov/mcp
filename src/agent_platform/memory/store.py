"""Conversation persistence using PydanticAI's message serialization."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Protocol

from pydantic_ai import ModelMessage, ModelMessagesTypeAdapter


class ConversationStore(Protocol):
    async def load(self, session_id: str) -> list[ModelMessage]: ...
    async def save(self, session_id: str, messages: list[ModelMessage]) -> None: ...
    async def delete(self, session_id: str) -> None: ...


class InMemoryStore:
    def __init__(self) -> None:
        self._data: dict[str, list[ModelMessage]] = {}

    async def load(self, session_id: str) -> list[ModelMessage]:
        return list(self._data.get(session_id, []))

    async def save(self, session_id: str, messages: list[ModelMessage]) -> None:
        self._data[session_id] = list(messages)

    async def delete(self, session_id: str) -> None:
        self._data.pop(session_id, None)


_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


class FileStore:
    """One JSON file per session. Swap for Postgres/Redis in production."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, session_id: str) -> Path:
        if not _SAFE_ID.match(session_id):
            raise ValueError(f"Invalid session id: {session_id!r}")
        return self.root / f"{session_id}.json"

    async def load(self, session_id: str) -> list[ModelMessage]:
        path = self._path(session_id)
        if not path.exists():
            return []
        data = await asyncio.to_thread(path.read_bytes)
        return ModelMessagesTypeAdapter.validate_json(data)

    async def save(self, session_id: str, messages: list[ModelMessage]) -> None:
        data = ModelMessagesTypeAdapter.dump_json(messages)
        await asyncio.to_thread(self._path(session_id).write_bytes, data)

    async def delete(self, session_id: str) -> None:
        self._path(session_id).unlink(missing_ok=True)


def create_store(backend: str) -> ConversationStore:
    if backend == "memory":
        return InMemoryStore()
    return FileStore(Path(backend))
