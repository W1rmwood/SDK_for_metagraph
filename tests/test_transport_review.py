import httpx
import pytest
import respx

from metagraph_sdk import MetagraphClient, RevisionConflictError
from metagraph_sdk.transport import CircuitBreaker, HTTPTransport


@pytest.mark.parametrize(
    ("base_url", "timeout", "retries", "message"),
    [
        ("storage.test", 30.0, 2, "absolute http://"),
        ("http://storage.test", 0.0, 2, "timeout"),
        ("http://storage.test", 30.0, -1, "retries"),
    ],
)
def test_transport_rejects_invalid_configuration(base_url, timeout, retries, message):
    with pytest.raises(ValueError, match=message):
        HTTPTransport(base_url, timeout=timeout, retries=retries)


def test_circuit_breaker_rejects_invalid_settings():
    with pytest.raises(ValueError, match="failure_threshold"):
        CircuitBreaker(failure_threshold=0)
    with pytest.raises(ValueError, match="recovery_seconds"):
        CircuitBreaker(recovery_seconds=0)


@pytest.mark.asyncio
@respx.mock
async def test_conflict_preserves_server_detail():
    respx.post("http://storage.test/api/v1/proposals/P1/decision").mock(
        return_value=httpx.Response(409, json={"error": "stale revision", "headRevision": 43})
    )

    async with MetagraphClient("http://storage.test") as client:
        with pytest.raises(RevisionConflictError) as caught:
            await client.decide_proposal("P1", {"approve": True, "reviewer": "human"})

    assert caught.value.status == 409
    assert caught.value.detail == {"error": "stale revision", "headRevision": 43}
