from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from .models import MemoryItem, MemoryScope

if TYPE_CHECKING:
    from .client import MetagraphClient


MemoryKind = Literal["Working", "Episodic", "Semantic"]


class Memory:
    def __init__(self, client: MetagraphClient, scope: MemoryScope):
        self.client = client
        self.scope = scope

    async def put(
        self,
        content: str,
        *,
        kind: MemoryKind = "Semantic",
        key: str | None = None,
        structured_fact: dict[str, dict] | None = None,
        tags: list[str] | None = None,
        source: str | None = None,
        author: str | None = None,
    ) -> MemoryItem:
        """Save a fact or structured value in the configured memory scope."""
        body: dict = {
            "scope": self.scope.model_dump(by_alias=True, exclude_none=True),
            "memoryKind": kind,
            "content": content,
        }
        if key is not None:
            body["key"] = key
        if structured_fact is not None:
            body["structuredFact"] = structured_fact
        if tags is not None:
            body["tags"] = tags
        if source is not None:
            body["source"] = source
        if author is not None:
            body["author"] = author
        return await self.client.put_memory(body)

    async def search(
        self,
        query_text: str | None = None,
        *,
        kind: MemoryKind | None = None,
        tags: list[str] | None = None,
        limit: int = 20,
        revision: int | None = None,
    ) -> list[MemoryItem]:
        """Search memory text, kind and tags within the configured scope."""
        body: dict = {
            "scope": self.scope.model_dump(by_alias=True, exclude_none=True),
            "limit": limit,
        }
        if query_text is not None:
            body["queryText"] = query_text
        if kind is not None:
            body["memoryKind"] = kind
        if tags is not None:
            body["tags"] = tags
        if revision is not None:
            body["revision"] = revision
        return await self.client.search_memory(body)
