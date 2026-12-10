"""Compile a small documented subset of MetaQuery/XQuery-like text to a structured query."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass

from .models import (
    FilterClause,
    StructuredQueryRequest,
    StructuredQueryResponse,
    TypedLiteral,
)

_IDENTIFIER = r"[A-Za-z_][A-Za-z0-9_]*"
_JSON_STRING = r'"(?:[^"\\]|\\.)*"'
_SCALAR = rf'(?:{_JSON_STRING}|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false)'
_HEADER = re.compile(
    rf'\s*for\s+\$(?P<var>{_IDENTIFIER})\s+in\s+elements\s*\(\s*(?P<element_type>{_JSON_STRING})\s*\)'
)
_CONDITION = re.compile(
    rf'\s*\$(?P<var>{_IDENTIFIER})\.(?P<field>{_IDENTIFIER})\s*(?P<operator>!=|>=|<=|=|>|<)\s*(?P<value>{_SCALAR})\s*'
)
_RETURN = re.compile(r"return\s*\{(?P<fields>[^{}]+)\}\s*\Z")
_FIELD = re.compile(
    rf'\s*(?P<name>{_IDENTIFIER})\s*:\s*\$(?P<var>{_IDENTIFIER})\.(?P<field>{_IDENTIFIER})\s*'
)
_OPERATORS = {"=": "eq", "!=": "neq", ">": "gt", ">=": "gte", "<": "lt", "<=": "lte"}
_BUILTINS = {"id", "kind", "type", "revision"}


@dataclass(frozen=True)
class CompiledQuery:
    request: StructuredQueryRequest
    fields: dict[str, str]

    def project(self, result: StructuredQueryResponse) -> StructuredQueryResponse:
        if result.rows is None:
            raise ValueError("The structured endpoint did not return projection rows")
        return result.model_copy(
            update={
                "rows": [
                    {alias: row.get(field) for alias, field in self.fields.items()}
                    for row in result.rows
                ],
                "column_types": {
                    alias: result.column_types[field]
                    for alias, field in self.fields.items()
                    if result.column_types and field in result.column_types
                } or None,
            }
        )


def storage_field(name: str) -> str:
    lowered = name.lower()
    return lowered if lowered in _BUILTINS else f"attributes.{name}"


def literal(token: str) -> TypedLiteral:
    value = json.loads(token)
    if isinstance(value, bool):
        return TypedLiteral(dataType="bool", value=value)
    if isinstance(value, int):
        if not -(2**63) <= value < 2**63:
            raise ValueError("Integer literal must fit int64")
        return TypedLiteral(dataType="int64", value=value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Floating-point literal must be finite")
        return TypedLiteral(dataType="float64", value=value)
    return TypedLiteral(dataType="string", value=value)


def compile_query(source: str, *, revision: int | None = None) -> CompiledQuery:
    if not isinstance(source, str) or not source.strip():
        raise ValueError("query source must be a non-empty string")

    header = _HEADER.match(source)
    if header is None:
        raise ValueError('Expected: for $x in elements("Type")')

    var = header["var"]
    pos = header.end()
    filters: list[FilterClause] = []
    pos = re.compile(r"\s*").match(source, pos).end()
    where = re.compile(r"where\s+").match(source, pos)
    if where:
        pos = where.end()
        while True:
            condition = _CONDITION.match(source, pos)
            if condition is None or condition["var"] != var:
                raise ValueError(f"Expected comparison on ${var}.field at character {pos + 1}")
            filters.append(
                FilterClause(
                    field=storage_field(condition["field"]),
                    operator=_OPERATORS[condition["operator"]],
                    value=literal(condition["value"]),
                )
            )
            pos = condition.end()
            pos = re.compile(r"\s*").match(source, pos).end()
            conjunction = re.compile(r"and\s+").match(source, pos)
            if conjunction is None:
                break
            pos = conjunction.end()

    pos = re.compile(r"\s*").match(source, pos).end()
    projection = _RETURN.match(source, pos)
    if projection is None:
        raise ValueError("Expected return {name: $x.Field}")

    fields: dict[str, str] = {}
    for entry in projection["fields"].split(","):
        field = _FIELD.fullmatch(entry)
        if field is None or field["var"] != var or field["name"] in fields:
            raise ValueError(f"Invalid or duplicate projection field: {entry.strip()}")
        fields[field["name"]] = storage_field(field["field"])

    return CompiledQuery(
        request=StructuredQueryRequest(
            element_type=json.loads(header["element_type"]),
            filters=filters or None,
            select_fields=list(dict.fromkeys(fields.values())),
            revision=revision,
        ),
        fields=fields,
    )
