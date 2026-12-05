"""Offline tool schema registration and argument validation; never executes tools."""
from __future__ import annotations

import inspect
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry
from referencing.exceptions import NoSuchResource


class SchemaRegistrationError(ValueError):
    """An invalid or duplicate tool definition, without echoing schema contents."""


class ArgumentsError(ValueError):
    """Arguments cannot safely be passed to the registered operation."""


@dataclass(frozen=True)
class ValidatedArguments:
    arguments: dict


def _json_copy(value):
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("JSON object keys must be strings")
        for item in value.values():
            _json_copy(item)
    elif isinstance(value, list):
        for item in value:
            _json_copy(item)
    elif value is not None and type(value) not in (str, int, float, bool):
        raise ValueError("non-JSON value")
    return json.loads(json.dumps(value, allow_nan=False))


def _check_references(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"$ref", "$dynamicRef"} and (not isinstance(item, str) or not item.startswith("#")):
                raise ValueError("external schema references are disabled")
            _check_references(item)
    elif isinstance(value, list):
        for item in value:
            _check_references(item)


def _no_retrieve(uri):
    raise cast(Callable[..., NoSuchResource], NoSuchResource)(ref=uri)


class SchemaRegistry:
    """Register trusted definitions once, then validate without invoking operations."""

    def __init__(self):
        self._definitions = {}

    def register(self, name: str, schema: dict, operation) -> None:
        if not isinstance(name, str) or not name.strip() or name in self._definitions:
            raise SchemaRegistrationError("invalid or duplicate tool name")
        try:
            snapshot = _json_copy(schema)
            if not isinstance(snapshot, dict) or snapshot.get("type") != "object":
                raise ValueError("tool arguments schema must describe an object")
            _check_references(snapshot)
            Draft202012Validator.check_schema(snapshot)
            validator = Draft202012Validator(snapshot, registry=cast(Callable[..., Registry], Registry)(retrieve=_no_retrieve))
            signature = inspect.signature(operation)
        except (ValueError, TypeError, SchemaError, RecursionError):
            raise SchemaRegistrationError("invalid tool schema or operation signature") from None
        self._definitions[name] = (validator, signature)

    def validate(self, name: str, arguments: dict) -> ValidatedArguments:
        if not isinstance(name, str) or name not in self._definitions:
            raise ArgumentsError("unknown tool")
        validator, signature = self._definitions[name]
        try:
            snapshot = _json_copy(arguments)
            if not isinstance(snapshot, dict):
                raise TypeError("arguments must be an object")
            # Never include ValidationError.message: it can contain supplied secrets.
            if next(validator.iter_errors(snapshot), None) is not None:
                raise ValueError("arguments fail schema validation")
            signature.bind(**snapshot)
        except Exception:  # noqa: BLE001
            # Boundary also covers unresolved local references and recursive schemas.
            raise ArgumentsError("invalid arguments or unresolved schema") from None
        return ValidatedArguments(snapshot)


def validate_arguments(schema: dict, arguments: dict) -> ValidatedArguments:
    """Validate standalone arguments using the same registration policy."""
    registry = SchemaRegistry()
    registry.register("arguments", schema, lambda **kwargs: None)
    return registry.validate("arguments", arguments)
