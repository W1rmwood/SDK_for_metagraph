from __future__ import annotations

from typing import Protocol

from .models import MemoryItem


class MemoryProtocol(Protocol):
    async def put(self, content: str, **kwargs: object) -> MemoryItem: ...

    async def search(self, query_text: str | None = None, **kwargs: object) -> list[MemoryItem]: ...


class LangGraphMemoryAdapter:
    """Narrow LangGraph-facing adapter; LangGraph itself is not imported."""

    def __init__(self, memory: MemoryProtocol):
        self.memory = memory

    async def remember(self, fact: str) -> MemoryItem:
        """Store a semantic fact through the configured memory interface."""
        return await self.memory.put(fact, kind="Semantic", source="langgraph-demo")

    async def recall(self, query: str) -> list[MemoryItem]:
        """Search memory using the narrow LangGraph adapter interface."""
        return await self.memory.search(query)
