from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from .models import MemoryItem

if TYPE_CHECKING:
    from .client import MetagraphClient


class MemoryScope(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    agent_id: str = Field(alias="agentId")
    user_id: str | None = Field(default=None, alias="userId")
    session_id: str | None = Field(default=None, alias="sessionId")
    task_id: str | None = Field(default=None, alias="taskId")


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
