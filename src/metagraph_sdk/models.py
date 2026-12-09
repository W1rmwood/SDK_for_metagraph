from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class APIModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="allow")

    def wire_dict(self, exclude_none: bool = True) -> dict[str, Any]:
        return self.model_dump(by_alias=True, exclude_none=exclude_none)


class TypedLiteral(APIModel):
    data_type: str = Field(alias="dataType")
    value: Any


class HealthResponse(APIModel):
    status: str
    head_revision: int = Field(alias="headRevision")
    engine: str


class RevisionInfo(APIModel):
    revision: int
    committed_at_utc: str = Field(alias="committedAtUtc")
    author: str | None = None
    comment: str | None = None


class LinkDto(APIModel):
    kind: str
    from_id: str = Field(alias="fromId")
    to_id: str = Field(alias="toId")
    source_port: str | None = Field(default=None, alias="sourcePort")
    target_port: str | None = Field(default=None, alias="targetPort")
    active: bool
    revision: int


class MetagraphElement(APIModel):
    id: str
    kind: str
    type: str
    revision: int
    attributes: dict[str, TypedLiteral] = Field(default_factory=dict)
    children: list[str] | None = None
    links: list[LinkDto] | None = None


class ElementMutationResponse(APIModel):
    id: str
    revision: int


class Subgraph(APIModel):
    root_id: str = Field(alias="rootId")
    revision: int
    elements: list[MetagraphElement]
    links: list[LinkDto]


class AxisValuePair(APIModel):
    axis: str
    value: TypedLiteral


class InternKeyResponse(APIModel):
    key_id: str = Field(alias="keyId")
    pair_ids: list[str] = Field(alias="pairIds")
    revision: int


class SliceMatch(APIModel):
    key_id: str = Field(alias="keyId")
    pairs: list[AxisValuePair]
    values: list[str]


class SliceResponse(APIModel):
    revision: int
    matches: list[SliceMatch]


class HistoryEvent(APIModel):
    revision: int
    timestamp_utc: str = Field(alias="timestampUtc")
    author: str | None = None
    change_type: str = Field(alias="changeType")
    details: dict[str, Any]


class HistoryResponse(APIModel):
    element_id: str = Field(alias="elementId")
    events: list[HistoryEvent]


class MemoryScope(APIModel):
    agent_id: str = Field(alias="agentId")
    user_id: str | None = Field(default=None, alias="userId")
    session_id: str | None = Field(default=None, alias="sessionId")
    task_id: str | None = Field(default=None, alias="taskId")


class MemoryItem(APIModel):
    id: str
    key_id: str = Field(alias="keyId")
    scope: MemoryScope
    memory_kind: Literal["Working", "Episodic", "Semantic"] = Field(alias="memoryKind")
    content: str
    tags: list[str] | None = None
    source: str | None = None
    author: str | None = None
    revision: int
    created_at_utc: str = Field(alias="createdAtUtc")


class ProposalOperation(APIModel):
    operation_type: Literal["CreateElement", "UpdateElement", "MutateLink", "InternKey"] = Field(alias="operationType")
    target_id: str | None = Field(default=None, alias="targetId")
    payload: dict[str, Any] = Field(default_factory=dict)


class Proposal(APIModel):
    proposal_id: str = Field(alias="proposalId")
    status: Literal["Pending", "Approved", "Rejected", "Conflicted"]
    base_revision: int = Field(alias="baseRevision")
    committed_revision: int | None = Field(default=None, alias="committedRevision")
    agent_id: str | None = Field(default=None, alias="agentId")
    reason: str | None = None
    operations: list[ProposalOperation]


class StorageEvent(APIModel):
    event_id: str = Field(alias="eventId")
    revision: int
    event_type: str = Field(alias="eventType")
    subject_id: str | None = Field(default=None, alias="subjectId")
    timestamp_utc: str = Field(alias="timestampUtc")
    payload: dict[str, Any] | None = None


class StructuredQueryResponse(APIModel):
    revision: int
    total_count: int = Field(alias="totalCount")
    elements: list[MetagraphElement] | None = None
    rows: list[dict[str, Any]] | None = None
    column_types: dict[str, str] | None = Field(default=None, alias="columnTypes")
