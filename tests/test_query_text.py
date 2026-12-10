import httpx
import pytest
import respx

from metagraph_sdk import MetagraphClient, compile_query


@pytest.mark.asyncio
@respx.mock
async def test_query_text_compiles_and_projects():
    route = respx.post("http://storage.test/api/v1/query/structured").mock(
        return_value=httpx.Response(200, json={
            "revision": 12,
            "totalCount": 1,
            "rows": [{"id": 101, "attributes.Name": "Ada"}],
            "columnTypes": {"id": "int64", "attributes.Name": "string"},
        })
    )

    async with MetagraphClient("http://storage.test") as client:
        result = await client.query_text(
            'for $s in elements("Student") where $s.Course >= 2 return {studentId: $s.Id, name: $s.Name}',
            revision=12,
        )

    body = route.calls.last.request.content
    assert b'"elementType":"Student"' in body
    assert b'"revision":12' in body
    assert b'"field":"attributes.Course"' in body
    assert b'"operator":"gte"' in body
    assert b'"value":{"dataType":"int64","value":2}' in body
    assert result.rows == [{"studentId": 101, "name": "Ada"}]


def test_query_text_compiles_builtin_id_and_attribute_name():
    compiled = compile_query(
        'for $s in elements("Student") where $s.Course >= 2 return {studentId: $s.Id, name: $s.Name}',
        revision=12,
    )
    assert compiled.fields == {"studentId": "id", "name": "attributes.Name"}
    assert compiled.request.revision == 12


def test_query_text_rejects_malformed_source():
    with pytest.raises(ValueError, match="Expected"):
        compile_query("select everything")
