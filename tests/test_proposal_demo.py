import sys
from pathlib import Path

import httpx
import pytest
import respx

sys.path.insert(0, str(Path(__file__).parents[1] / "examples"))

from langgraph_demo import run_proposal_create, run_proposal_decide


@pytest.mark.asyncio
@respx.mock
async def test_proposal_create_uses_head_revision(monkeypatch):
    monkeypatch.setenv("METAGRAPH_URL", "http://storage.test")
    monkeypatch.setenv("METAGRAPH_AGENT_ID", "demo-agent")

    respx.get("http://storage.test/api/v1/revisions/head").mock(
        return_value=httpx.Response(200, json={"revision": 42, "committedAtUtc": "2026-01-01T00:00:00Z"})
    )
    create_route = respx.post("http://storage.test/api/v1/proposals").mock(
        return_value=httpx.Response(201, json={
            "proposalId": "P#42",
            "status": "Pending",
            "baseRevision": 42,
            "operations": [{"operationType": "CreateElement", "payload": {"type": "DemoElement"}}],
        })
    )

    result = await run_proposal_create(
        "Create demo element",
        "CreateElement",
        None,
        {"type": "DemoElement"},
    )

    assert result["proposalId"] == "P#42"
    assert result["status"] == "Pending"
    body = create_route.calls.last.request.content
    assert b'"baseRevision":42' in body
    assert b'"targetId"' not in body


@pytest.mark.asyncio
@respx.mock
async def test_proposal_decide_sends_approve_separately(monkeypatch):
    monkeypatch.setenv("METAGRAPH_URL", "http://storage.test")

    decide_route = respx.post("http://storage.test/api/v1/proposals/P%2342/decision").mock(
        return_value=httpx.Response(200, json={
            "proposalId": "P#42",
            "status": "Approved",
            "baseRevision": 42,
            "committedRevision": 43,
            "operations": [],
        })
    )

    result = await run_proposal_decide("P#42", True, "human-reviewer", "approved demo")

    assert result["status"] == "Approved"
    body = decide_route.calls.last.request.content
    assert b'"approve":true' in body
    assert b'"reviewer":"human-reviewer"' in body
