import os

import pytest

from metagraph_sdk import MemoryScope, MetagraphClient


@pytest.mark.asyncio
async def test_live_storage_memory_roundtrip():
    base_url = os.getenv("METAGRAPH_TEST_URL")
    if not base_url:
        pytest.skip("METAGRAPH_TEST_URL is not configured")

    scope = MemoryScope(
        agentId="sdk-integration-agent",
        userId="integration-user",
        sessionId="integration-session",
        taskId="sdk-roundtrip",
    )
    async with MetagraphClient(base_url, timeout=10.0) as client:
        memory = client.memory(scope)
        await memory.put("integration fact: Python", kind="Semantic", source="pytest", tags=["integration"])
        found = await memory.search("Python", kind="Semantic", tags=["integration"])
        assert any("Python" in item.content for item in found)
