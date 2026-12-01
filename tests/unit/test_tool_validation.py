"""Validate the execution boundary without using a model or real filesystem tools."""
from unittest.mock import Mock, patch

import pytest

from mendtrace.runtime.validation import ArgumentsError, SchemaRegistrationError, SchemaRegistry

SCHEMA = {"type": "object", "properties": {"offset": {"type": "integer", "minimum": 1}},
          "additionalProperties": False}


@pytest.mark.parametrize("arguments", [{"offset": True}, {"offset": -1}, {"offset": "1"}, {"extra": 1}, [],
                                        {"offset": float("nan")}])
def test_invalid_arguments_never_reach_operation(arguments):
    operation = Mock()
    registry = SchemaRegistry()
    registry.register("read", SCHEMA, lambda offset=1: None)
    with pytest.raises(ArgumentsError):
        validated = registry.validate("read", arguments)
        operation(**validated.arguments)
    operation.assert_not_called()


def test_defaults_not_inserted_and_snapshots_do_not_change_after_registration():
    schema = {"type": "object", "properties": {"offset": {"type": "integer", "default": 1}}}
    registry = SchemaRegistry()
    registry.register("read", schema, lambda offset=1: offset)
    schema["properties"]["offset"]["type"] = "string"
    assert registry.validate("read", {}).arguments == {}
    assert registry.validate("read", {"offset": 2}).arguments == {"offset": 2}


@pytest.mark.parametrize("schema", [{"type": "bad"}, {"type": "object", "$ref": "https://example.invalid/schema"},
                                    {"type": "object", "properties": {"x": {"$ref": "file:///secret"}}}])
def test_invalid_or_external_schema_is_rejected_without_network(schema):
    with patch("socket.socket") as network:
        with pytest.raises(SchemaRegistrationError):
            SchemaRegistry().register("read", schema, lambda **kwargs: None)
        network.assert_not_called()


def test_duplicate_unknown_and_signature_errors_are_distinct_and_safe():
    registry = SchemaRegistry()
    registry.register("read", {"type": "object"}, lambda required: required)
    with pytest.raises(SchemaRegistrationError):
        registry.register("read", SCHEMA, lambda: None)
    for name, args in [("missing", {}), ("read", {}), ("read", {"secret": "PRIVATE_TEST_VALUE"})]:
        with pytest.raises(ArgumentsError) as error:
            registry.validate(name, args)
        assert "PRIVATE_TEST_VALUE" not in str(error.value)


def test_internal_reference_and_nested_argument_copy():
    registry = SchemaRegistry()
    schema = {"type": "object", "$defs": {"item": {"type": "integer"}},
              "properties": {"items": {"type": "array", "items": {"$ref": "#/$defs/item"}}}}
    registry.register("read", schema, lambda items: None)
    args = {"items": [1]}
    validated = registry.validate("read", args)
    args["items"].append("bad")
    assert validated.arguments == {"items": [1]}
    with pytest.raises(ArgumentsError):
        registry.validate("read", args)


@pytest.mark.parametrize("arguments", [{}, {"mode": "other"}, {1: "value"}, {"mode": object()}])
def test_required_enum_and_json_shapes(arguments):
    registry = SchemaRegistry()
    registry.register("mode", {"type": "object", "required": ["mode"],
                              "properties": {"mode": {"enum": ["read"]}}}, lambda mode: mode)
    with pytest.raises(ArgumentsError):
        registry.validate("mode", arguments)


def test_missing_local_reference_fails_without_fetching():
    registry = SchemaRegistry()
    registry.register("read", {"type": "object", "$ref": "#/$defs/missing"}, lambda **kwargs: None)
    with patch("socket.socket") as network:
        with pytest.raises(ArgumentsError):
            registry.validate("read", {})
        network.assert_not_called()
