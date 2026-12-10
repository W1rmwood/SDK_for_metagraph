import httpx
import pytest
import respx

from metagraph_sdk import (
    MetagraphClient,
    RevisionConflictError,
    TimeoutError,
    UnavailableError,
)


@pytest.fixture
async def client():
    async with MetagraphClient("http://storage.test", timeout=0.1, retries=2) as value:
        yield value


@pytest.mark.asyncio
@respx.mock
async def test_health_and_revision(client):
    respx.get("http://storage.test/health").mock(return_value=httpx.Response(200, json={"status": "Healthy", "headRevision": 7, "engine": "ZoneTree-LSM"}))
    respx.get("http://storage.test/api/v1/revisions/head").mock(return_value=httpx.Response(200, json={"revision": 7, "committedAtUtc": "2026-01-01T00:00:00Z"}))
    assert (await client.health()).head_revision == 7
    assert (await client.head_revision()).revision == 7


@pytest.mark.asyncio
@respx.mock
async def test_element_paths_and_revision_parameters(client):
    route_get = respx.get("http://storage.test/api/v1/elements/Atom%23101", params={"revision": "0", "includeChildren": "false", "includeLinks": "true"}).mock(
        return_value=httpx.Response(200, json={"id": "Atom#101", "kind": "Atom", "type": "Test", "revision": 0, "attributes": {}})
    )
    element = await client.get_element("Atom#101", revision=0, include_children=False, include_links=True)
    assert element.revision == 0
    assert route_get.called

    route_update = respx.patch("http://storage.test/api/v1/elements/Atom%23101").mock(return_value=httpx.Response(200, json={"id": "Atom#101", "revision": 8}))
    await client.update_element("Atom#101", {"setAttributes": {}, "removeAttributes": [], "addChildren": [], "removeChildren": [], "author": "sdk"})
    assert route_update.called


@pytest.mark.asyncio
@respx.mock
async def test_create_subgraph_multidimensional_and_links(client):
    respx.post("http://storage.test/api/v1/elements").mock(return_value=httpx.Response(201, json={"id": "Atom#2", "revision": 1}))
    assert (await client.create_element({"type": "Test", "attributes": {}, "children": [], "author": "sdk"})).revision == 1

    respx.get(url__regex=r".*/api/v1/elements/[^/]+/subgraph").mock(return_value=httpx.Response(200, json={"rootId": "Atom#2", "revision": 1, "elements": [], "links": []}))
    subgraph = await client.get_subgraph("Atom#2", revision=0, max_depth=3, follow_containment=False, follow_edges=True)
    assert subgraph.revision == 1

    respx.post("http://storage.test/api/v1/multidimensional/keys/intern").mock(return_value=httpx.Response(200, json={"keyId": "Key#1", "pairIds": ["Pair#1"], "revision": 2}))
    await client.intern_multidimensional_key({"pairs": [{"axis": "Axis:Course", "value": {"dataType": "string", "value": "AI"}}]})

    respx.post("http://storage.test/api/v1/multidimensional/slice").mock(return_value=httpx.Response(200, json={"revision": 2, "matches": []}))
    assert (await client.query_multidimensional_slice({"revision": 0, "mustContainPairs": []})).revision == 2

    respx.post("http://storage.test/api/v1/links").mock(return_value=httpx.Response(200, json={"id": "Link#1", "revision": 3}))
    await client.mutate_link({"kind": "Edge", "fromId": "Atom#1", "toId": "Atom#2", "active": False})


@pytest.mark.asyncio
@respx.mock
async def test_structured_query_history_memory_and_proposals(client):
    respx.post("http://storage.test/api/v1/query/structured").mock(return_value=httpx.Response(200, json={"revision": 4, "totalCount": 0, "elements": [], "rows": [], "columnTypes": {}}))
    result = await client.execute_structured_query({"elementType": "Student", "filters": [], "skip": 0, "take": 100, "revision": 0})
    assert result.total_count == 0

    respx.get(url__regex=r".*/api/v1/history/elements/Atom%23101").mock(return_value=httpx.Response(200, json={"elementId": "Atom#101", "events": []}))
    assert (await client.get_element_history("Atom#101", from_revision=0, to_revision=5)).element_id == "Atom#101"

    respx.post("http://storage.test/api/v1/memory/items").mock(return_value=httpx.Response(200, json={"id": "Mem#1", "keyId": "Key#1", "scope": {"agentId": "a"}, "memoryKind": "Semantic", "content": "Python", "revision": 5, "createdAtUtc": "2026-01-01T00:00:00Z"}))
    await client.put_memory({"scope": {"agentId": "a"}, "memoryKind": "Semantic", "content": "Python"})

    respx.post("http://storage.test/api/v1/memory/search").mock(return_value=httpx.Response(200, json=[]))
    assert await client.search_memory({"scope": {"agentId": "a"}, "queryText": "Python", "revision": 0, "limit": 20}) == []

    respx.post("http://storage.test/api/v1/proposals").mock(return_value=httpx.Response(201, json={"proposalId": "P#1", "status": "Pending", "baseRevision": 5, "operations": [{"operationType": "UpdateElement", "targetId": "Atom#1", "payload": {}}]}))
    proposal = await client.create_proposal({"agentId": "a", "baseRevision": 5, "reason": "test", "operations": [{"operationType": "UpdateElement", "targetId": "Atom#1", "payload": {}}]})
    assert proposal.status == "Pending"

    respx.post("http://storage.test/api/v1/proposals/P%231/decision").mock(return_value=httpx.Response(200, json={"proposalId": "P#1", "status": "Approved", "baseRevision": 5, "operations": []}))
    decided = await client.decide_proposal("P#1", {"approve": True, "reviewer": "human", "comment": "ok"})
    assert decided.status == "Approved"


@pytest.mark.asyncio
@respx.mock
async def test_events_and_same_revision_batch(client):
    route = respx.get("http://storage.test/api/v1/events/stream", params={"sinceRevision": "10", "eventTypes": ["ElementCreated", "ElementUpdated"]}).mock(
        return_value=httpx.Response(200, json=[
            {"eventId": "E1", "revision": 10, "eventType": "ElementCreated", "timestampUtc": "2026-01-01T00:00:00Z"},
            {"eventId": "E2", "revision": 10, "eventType": "ElementUpdated", "timestampUtc": "2026-01-01T00:00:01Z"},
        ])
    )
    events = await client.events(10, event_types=["ElementCreated", "ElementUpdated"])
    assert [event.event_id for event in events] == ["E1", "E2"]
    assert route.called


@pytest.mark.asyncio
@respx.mock
async def test_event_stream_preserves_all_events_at_same_revision(client):
    respx.get("http://storage.test/api/v1/events/stream").mock(
        return_value=httpx.Response(200, json=[
            {"eventId": "E1", "revision": 10, "eventType": "ElementCreated", "timestampUtc": "2026-01-01T00:00:00Z"},
            {"eventId": "E2", "revision": 10, "eventType": "ElementUpdated", "timestampUtc": "2026-01-01T00:00:01Z"},
        ])
    )
    collected = [event.event_id async for event in client.event_stream(10)]
    assert collected == ["E1", "E2"]


@pytest.mark.asyncio
@respx.mock
async def test_memory_scope_is_not_mixed(client):
    from metagraph_sdk import MemoryScope

    route = respx.post("http://storage.test/api/v1/memory/search").mock(return_value=httpx.Response(200, json=[]))
    memory = client.memory(MemoryScope(agentId="assistant", userId="alice", sessionId="s1", taskId="t1"))
    await memory.search("Python", kind="Semantic", tags=["language"], limit=5, revision=0)
    body = route.calls.last.request.content
    assert b'"agentId":"assistant"' in body
    assert b'"userId":"alice"' in body
    assert b'"sessionId":"s1"' in body
    assert b'"taskId":"t1"' in body
    assert b'"memoryKind":"Semantic"' in body
    assert b'"queryText":"Python"' in body
    assert b'"revision":0' in body


@pytest.mark.asyncio
@respx.mock
async def test_typed_requests_preserve_zero_false_and_empty_lists(client):
    from metagraph_sdk import LinkMutationRequest, SliceRequest, UpdateElementRequest

    update_route = respx.patch("http://storage.test/api/v1/elements/Atom%23101").mock(
        return_value=httpx.Response(200, json={"id": "Atom#101", "revision": 0})
    )
    await client.update_element(
        "Atom#101",
        UpdateElementRequest(removeAttributes=[], removeChildren=[], author="sdk"),
    )
    update_body = update_route.calls.last.request.content
    assert b'"removeAttributes":[]' in update_body
    assert b'"removeChildren":[]' in update_body

    slice_route = respx.post("http://storage.test/api/v1/multidimensional/slice").mock(
        return_value=httpx.Response(200, json={"revision": 0, "matches": []})
    )
    await client.query_multidimensional_slice(SliceRequest(revision=0, mustContainPairs=[]))
    assert b'"revision":0' in slice_route.calls.last.request.content

    link_route = respx.post("http://storage.test/api/v1/links").mock(
        return_value=httpx.Response(200, json={"id": "Link#1", "revision": 0})
    )
    await client.mutate_link(
        LinkMutationRequest(kind="Edge", fromId="Atom#1", toId="Atom#2", active=False)
    )
    assert b'"active":false' in link_route.calls.last.request.content


@pytest.mark.asyncio
@respx.mock
async def test_revision_conflict_is_distinct_and_no_retry(client):
    route = respx.post("http://storage.test/api/v1/proposals/P1/decision").mock(
        return_value=httpx.Response(409, json={"error": "conflict"})
    )
    with pytest.raises(RevisionConflictError) as error:
        await client.decide_proposal("P1", {"approve": True, "reviewer": "human"})
    assert error.value.status == 409
    assert route.call_count == 1
    assert client.transport.circuit_breaker.failures == 0


@pytest.mark.asyncio
@respx.mock
async def test_search_retries_but_write_timeout_does_not_repeat(client):
    search_route = respx.post("http://storage.test/api/v1/memory/search").mock(side_effect=[httpx.Response(503), httpx.Response(200, json=[])])
    assert await client.search_memory({"scope": {"agentId": "a"}}) == []
    assert search_route.call_count == 2

    write_route = respx.post("http://storage.test/api/v1/memory/items").mock(side_effect=httpx.TimeoutException("lost response"))
    with pytest.raises(TimeoutError):
        await client.put_memory({"scope": {"agentId": "a"}, "memoryKind": "Semantic", "content": "Python"})
    assert write_route.call_count == 1


@pytest.mark.asyncio
@respx.mock
async def test_circuit_breaker_opens_on_transient_failures(client):
    route = respx.get("http://storage.test/health").mock(return_value=httpx.Response(503))
    for _ in range(5):
        with pytest.raises(UnavailableError):
            await client.health()
    assert route.call_count >= 5
    with pytest.raises(UnavailableError):
        await client.health()
