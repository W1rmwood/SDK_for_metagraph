from __future__ import annotations

from typing import Protocol


class MemoryProtocol(Protocol):
    async def put(self, content: str, **kwargs: object) -> object: ...

    async def search(self, query_text: str | None = None, **kwargs: object) -> list[object]: ...


class LangGraphMemoryAdapter:
    """Narrow LangGraph-facing adapter; LangGraph itself is not imported."""

    def __init__(self, memory: MemoryProtocol):
        self.memory = memory

    async def remember(self, fact: str) -> object:
        return await self.memory.put(fact, kind="Semantic", source="langgraph-demo")

    async def recall(self, query: str) -> list[object]:
        return await self.memory.search(query)
