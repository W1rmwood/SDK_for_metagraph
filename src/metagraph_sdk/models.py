from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class APIModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="allow")

    def wire_dict(self, exclude_none: bool = True) -> dict[str, Any]:
        return self.model_dump(by_alias=True, exclude_none=exclude_none)


class TypedLiteral(APIModel):
    data_type: Literal["bool", "int64", "decimal", "float64", "string", "bytes", "dateTime", "date", "time", "duration", "guid", "gepRef"] = Field(alias="dataType")
    value: Any


class HealthResponse(APIModel):
    status: str
    head_revision: int = Field(alias="headRevision")
    engine: str


class RevisionInfo(APIModel):
    revision: int = Field(ge=0, le=2**64 - 1)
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
    agent_id: str = Field(min_length=1, alias="agentId")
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


class CreateElementRequest(APIModel):
    type: str
    attributes: dict[str, TypedLiteral] | None = None
    children: list[str] | None = None
    author: str | None = None
    comment: str | None = None


class UpdateElementRequest(APIModel):
    set_attributes: dict[str, TypedLiteral] | None = Field(default=None, alias="setAttributes")
    remove_attributes: list[str] | None = Field(default=None, alias="removeAttributes")
    add_children: list[str] | None = Field(default=None, alias="addChildren")
    remove_children: list[str] | None = Field(default=None, alias="removeChildren")
    author: str | None = None
    comment: str | None = None


class InternKeyRequest(APIModel):
    pairs: list[AxisValuePair] = Field(min_length=1)
    attach_values: list[str] | None = Field(default=None, alias="attachValues")


class SliceRequest(APIModel):
    must_contain_pairs: list[AxisValuePair] | None = Field(default=None, alias="mustContainPairs")
    contains_gep_id: str | None = Field(default=None, alias="containsGepId")
    revision: int | None = None


class LinkMutationRequest(APIModel):
    kind: str
    from_id: str = Field(alias="fromId")
    to_id: str = Field(alias="toId")
    source_port: str | None = Field(default=None, alias="sourcePort")
    target_port: str | None = Field(default=None, alias="targetPort")
    active: bool
    author: str | None = None


class FilterClause(APIModel):
    field: str
    operator: Literal["eq", "neq", "gt", "gte", "lt", "lte", "startsWith", "contains", "in"]
    value: TypedLiteral


class TraversalStep(APIModel):
    direction: Literal["outbound", "inbound", "children", "parents", "keysWithMember"]
    link_kind: str = Field(alias="linkKind")
    target_type: str | None = Field(default=None, alias="targetType")
    max_depth: int = Field(default=1, ge=1, le=10, alias="maxDepth")


class SortClause(APIModel):
    field: str
    descending: bool = False


class AggregateClause(APIModel):
    function: Literal["count", "sum", "min", "max", "avg"]
    alias: str
    field: str | None = None


class StructuredQueryRequest(APIModel):
    element_type: str | None = Field(default=None, alias="elementType")
    filters: list[FilterClause] | None = None
    traversals: list[TraversalStep] | None = None
    select_fields: list[str] | None = Field(default=None, alias="selectFields")
    group_by_fields: list[str] | None = Field(default=None, alias="groupByFields")
    aggregates: list[AggregateClause] | None = None
    order_by: list[SortClause] | None = Field(default=None, alias="orderBy")
    skip: int = Field(default=0, ge=0)
    take: int = Field(default=100, ge=1)
    revision: int | None = None


class MemoryPutRequest(APIModel):
    scope: MemoryScope
    memory_kind: Literal["Working", "Episodic", "Semantic"] = Field(alias="memoryKind")
    key: str | None = None
    content: str
    structured_fact: dict[str, TypedLiteral] | None = Field(default=None, alias="structuredFact")
    tags: list[str] | None = None
    source: str | None = None
    author: str | None = None


class MemorySearchRequest(APIModel):
    scope: MemoryScope
    memory_kind: Literal["Working", "Episodic", "Semantic"] | None = Field(default=None, alias="memoryKind")
    query_text: str | None = Field(default=None, alias="queryText")
    tags: list[str] | None = None
    limit: int = Field(default=20, ge=0)
    revision: int | None = None


class ProposalOperation(APIModel):
    operation_type: Literal["CreateElement", "UpdateElement", "MutateLink", "InternKey"] = Field(alias="operationType")
    target_id: str | None = Field(default=None, alias="targetId")
    payload: dict[str, Any] = Field(default_factory=dict)


class CreateProposalRequest(APIModel):
    agent_id: str = Field(min_length=1, alias="agentId")
    session_id: str | None = Field(default=None, alias="sessionId")
    base_revision: int = Field(ge=0, le=2**64 - 1, alias="baseRevision")
    reason: str
    operations: list[ProposalOperation]


class ProposalDecisionRequest(APIModel):
    approve: bool
    reviewer: str
    comment: str | None = None


class Proposal(APIModel):
    proposal_id: str = Field(alias="proposalId")
    status: Literal["Pending", "Approved", "Rejected", "Conflicted"]
    base_revision: int = Field(ge=0, le=2**64 - 1, alias="baseRevision")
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
