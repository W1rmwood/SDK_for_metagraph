from __future__ import annotations

from collections.abc import Iterable
from types import TracebackType
from typing import Any, Self, TypeVar
from urllib.parse import quote

from pydantic import BaseModel, ValidationError

from .memory import Memory
from .models import (
    ElementMutationResponse,
    HealthResponse,
    HistoryResponse,
    InternKeyResponse,
    MemoryItem,
    MemoryScope,
    MetagraphElement,
    Proposal,
    RevisionInfo,
    SliceResponse,
    StorageEvent,
    StructuredQueryResponse,
    Subgraph,
)
from .transport import HTTPTransport, InvalidResponseError

T = TypeVar("T", bound=BaseModel)


class MetagraphClient:
    def __init__(self, base_url: str, timeout: float = 30.0, *, retries: int = 2):
        self.transport = HTTPTransport(base_url, timeout=timeout, retries=retries)

    async def __aenter__(self) -> Self:
        await self.transport.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.transport.__aexit__(exc_type, exc, tb)

    async def aclose(self) -> None:
        await self.transport.aclose()

    def memory(self, scope: MemoryScope) -> Memory:
        return Memory(self, scope)

    def _parse(self, model: type[T], data: Any, operation_name: str) -> T:
        try:
            return model.model_validate(data)
        except ValidationError as exc:
            raise InvalidResponseError(
                f"Invalid response during {operation_name}: {exc}", cause=exc
            ) from exc

    async def health(self) -> HealthResponse:
        """Check storage availability and return the health payload."""
        data = await self.transport.request("GET", "/health", allow_retry=True, operation_name="health")
        return self._parse(HealthResponse, data, "health")

    async def head_revision(self) -> RevisionInfo:
        data = await self.transport.request("GET", "/api/v1/revisions/head", allow_retry=True, operation_name="head revision")
        return self._parse(RevisionInfo, data, "head revision")

    @staticmethod
    def _id_segment(element_id: str) -> str:
        return quote(element_id, safe="")

    async def create_element(self, request: dict[str, Any] | BaseModel) -> ElementMutationResponse:
        body = request.model_dump(by_alias=True, exclude_none=True) if isinstance(request, BaseModel) else request
        data = await self.transport.request("POST", "/api/v1/elements", json=body, operation_name="create element")
        return self._parse(ElementMutationResponse, data, "create element")

    async def get_element(
        self,
        element_id: str,
        *,
        revision: int | None = None,
        include_children: bool | None = None,
        include_links: bool | None = None,
    ) -> MetagraphElement:
        params = {
            "revision": revision,
            "includeChildren": include_children,
            "includeLinks": include_links,
        }
        data = await self.transport.request(
            "GET",
            f"/api/v1/elements/{self._id_segment(element_id)}",
            params=params,
            allow_retry=True,
            operation_name="get element",
        )
        return self._parse(MetagraphElement, data, "get element")

    async def update_element(self, element_id: str, request: dict[str, Any] | BaseModel) -> ElementMutationResponse:
        body = request.model_dump(by_alias=True, exclude_none=True) if isinstance(request, BaseModel) else request
        data = await self.transport.request(
            "PATCH",
            f"/api/v1/elements/{self._id_segment(element_id)}",
            json=body,
            operation_name="update element",
        )
        return self._parse(ElementMutationResponse, data, "update element")

    async def get_subgraph(
        self,
        element_id: str,
        *,
        revision: int | None = None,
        max_depth: int | None = None,
        follow_containment: bool | None = None,
        follow_edges: bool | None = None,
    ) -> Subgraph:
        params = {
            "revision": revision,
            "maxDepth": max_depth,
            "followContainment": follow_containment,
            "followEdges": follow_edges,
        }
        data = await self.transport.request(
            "GET",
            f"/api/v1/elements/{self._id_segment(element_id)}/subgraph",
            params=params,
            allow_retry=True,
            operation_name="get subgraph",
        )
        return self._parse(Subgraph, data, "get subgraph")

    async def intern_multidimensional_key(self, request: dict[str, Any] | BaseModel) -> InternKeyResponse:
        body = request.model_dump(by_alias=True, exclude_none=True) if isinstance(request, BaseModel) else request
        data = await self.transport.request(
            "POST",
            "/api/v1/multidimensional/keys/intern",
            json=body,
            operation_name="intern multidimensional key",
        )
        return self._parse(InternKeyResponse, data, "intern multidimensional key")

    async def query_multidimensional_slice(self, request: dict[str, Any] | BaseModel) -> SliceResponse:
        body = request.model_dump(by_alias=True, exclude_none=True) if isinstance(request, BaseModel) else request
        data = await self.transport.request(
            "POST",
            "/api/v1/multidimensional/slice",
            json=body,
            allow_retry=True,
            operation_name="query multidimensional slice",
        )
        return self._parse(SliceResponse, data, "query multidimensional slice")

    async def mutate_link(self, request: dict[str, Any] | BaseModel) -> ElementMutationResponse:
        body = request.model_dump(by_alias=True, exclude_none=True) if isinstance(request, BaseModel) else request
        data = await self.transport.request("POST", "/api/v1/links", json=body, operation_name="mutate link")
        return self._parse(ElementMutationResponse, data, "mutate link")

    async def execute_structured_query(self, request: dict[str, Any] | BaseModel) -> StructuredQueryResponse:
        body = request.model_dump(by_alias=True, exclude_none=True) if isinstance(request, BaseModel) else request
        data = await self.transport.request(
            "POST",
            "/api/v1/query/structured",
            json=body,
            allow_retry=True,
            operation_name="structured query",
        )
        return self._parse(StructuredQueryResponse, data, "structured query")

    async def query_text(self, source: str, *, revision: int | None = None) -> StructuredQueryResponse:
        """Compile the supported text subset and execute it as a structured query."""
        from .query_text import compile_query

        compiled = compile_query(source, revision=revision)
        result = await self.execute_structured_query(compiled.request)
        return compiled.project(result)

    async def get_element_history(
        self,
        element_id: str,
        *,
        from_revision: int | None = None,
        to_revision: int | None = None,
    ) -> HistoryResponse:
        params = {"fromRevision": from_revision, "toRevision": to_revision}
        data = await self.transport.request(
            "GET",
            f"/api/v1/history/elements/{self._id_segment(element_id)}",
            params=params,
            allow_retry=True,
            operation_name="element history",
        )
        return self._parse(HistoryResponse, data, "element history")

    async def put_memory(self, request: dict[str, Any] | BaseModel) -> MemoryItem:
        body = request.model_dump(by_alias=True, exclude_none=True) if isinstance(request, BaseModel) else request
        data = await self.transport.request("POST", "/api/v1/memory/items", json=body, operation_name="put memory")
        return self._parse(MemoryItem, data, "put memory")

    async def search_memory(self, request: dict[str, Any] | BaseModel) -> list[MemoryItem]:
        body = request.model_dump(by_alias=True, exclude_none=True) if isinstance(request, BaseModel) else request
        data = await self.transport.request(
            "POST",
            "/api/v1/memory/search",
            json=body,
            allow_retry=True,
            operation_name="search memory",
        )
        try:
            return [MemoryItem.model_validate(item) for item in data]
        except (ValidationError, TypeError) as exc:
            raise InvalidResponseError(f"Invalid memory search response: {exc}", cause=exc) from exc

    async def create_proposal(self, request: dict[str, Any] | BaseModel) -> Proposal:
        body = request.model_dump(by_alias=True, exclude_none=True) if isinstance(request, BaseModel) else request
        data = await self.transport.request("POST", "/api/v1/proposals", json=body, operation_name="create proposal")
        return self._parse(Proposal, data, "create proposal")

    async def decide_proposal(self, proposal_id: str, request: dict[str, Any] | BaseModel) -> Proposal:
        body = request.model_dump(by_alias=True, exclude_none=True) if isinstance(request, BaseModel) else request
        data = await self.transport.request(
            "POST",
            f"/api/v1/proposals/{quote(proposal_id, safe='')}/decision",
            json=body,
            operation_name="decide proposal",
        )
        return self._parse(Proposal, data, "decide proposal")

    async def events(
        self,
        since_revision: int,
        *,
        event_types: Iterable[str] | None = None,
    ) -> list[StorageEvent]:
        params: dict[str, Any] = {"sinceRevision": since_revision}
        if event_types is not None:
            params["eventTypes"] = list(event_types)
        data = await self.transport.request(
            "GET",
            "/api/v1/events/stream",
            params=params,
            allow_retry=True,
            operation_name="events",
        )
        try:
            return [StorageEvent.model_validate(item) for item in data]
        except (ValidationError, TypeError) as exc:
            raise InvalidResponseError(f"Invalid events response: {exc}", cause=exc) from exc

    async def event_stream(self, since_revision: int, *, event_types: Iterable[str] | None = None):
        batch = await self.events(since_revision, event_types=event_types)
        for event in batch:
            yield event
