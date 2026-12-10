import httpx
import pytest
import respx

from metagraph_sdk import (
    HTTPError,
    MetagraphClient,
    NotFoundError,
    RevisionConflictError,
    UnavailableError,
)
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


@pytest.mark.asyncio
@respx.mock
async def test_temporary_http_408_affects_circuit_breaker():
    route = respx.get("http://storage.test/health").mock(
        return_value=httpx.Response(408, json={"error": "request timeout"})
    )

    async with MetagraphClient("http://storage.test", retries=0) as client:
        threshold = client.transport.circuit_breaker.failure_threshold
        for _ in range(threshold):
            with pytest.raises(HTTPError) as caught:
                await client.health()
            assert caught.value.status == 408

        assert route.call_count == threshold
        with pytest.raises(UnavailableError, match="Circuit breaker is open"):
            await client.health()


@pytest.mark.asyncio
@respx.mock
async def test_404_is_distinct_and_not_retried():
    route = respx.get("http://storage.test/api/v1/elements/Missing%231").mock(
        return_value=httpx.Response(404, json={"error": "element not found"})
    )

    async with MetagraphClient("http://storage.test") as client:
        with pytest.raises(NotFoundError) as caught:
            await client.get_element("Missing#1")

    assert caught.value.status == 404
    assert caught.value.detail == {"error": "element not found"}
    assert route.call_count == 1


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


def test_models_reject_invalid_contract_values():
    from pydantic import ValidationError

    from metagraph_sdk.models import (
        CreateProposalRequest,
        InternKeyRequest,
        MemoryScope,
        MemorySearchRequest,
    )

    with pytest.raises(ValidationError):
        MemoryScope(agentId="")
    with pytest.raises(ValidationError):
        MemorySearchRequest(scope=MemoryScope(agentId="agent"), limit=-1)
    with pytest.raises(ValidationError):
        InternKeyRequest(pairs=[])
    with pytest.raises(ValidationError):
        CreateProposalRequest(agentId="agent", baseRevision=-1, reason="test", operations=[])
