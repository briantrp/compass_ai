from __future__ import annotations

import json

from frappe.tests import UnitTestCase

from compass_ai.constants import TOOL_ARGS_MAX_BYTES
from compass_ai.tools.schema import ToolArgError, parse_arguments

SCHEMA = {
	"type": "object",
	"properties": {
		"q": {"type": "string", "minLength": 2, "maxLength": 5},
		"n": {"type": "integer", "minimum": 1, "maximum": 10},
		"x": {"type": "number"},
		"f": {"type": "boolean"},
		"mode": {"type": "string", "enum": ["a", "b"]},
		"tags": {"type": "array", "maxItems": 2, "items": {"type": "string"}},
		"free": {"type": "object"},
	},
	"required": ["q"],
	"additionalProperties": False,
}


def field_of(raw: str) -> str:
	try:
		parse_arguments(raw, SCHEMA)
	except ToolArgError as exc:
		return exc.field
	return ""


class TestToolSchema(UnitTestCase):
	def test_valid_arguments_pass(self):
		raw = json.dumps({"q": "abc", "n": 3, "x": 1.5, "f": True, "mode": "a", "tags": ["t"], "free": {}})
		self.assertEqual(parse_arguments(raw, SCHEMA)["n"], 3)

	def test_empty_string_is_empty_object(self):
		self.assertEqual(parse_arguments("", {"type": "object"}), {})

	def test_bool_is_not_an_integer(self):
		self.assertEqual(field_of('{"q": "abc", "n": true}'), "n")

	def test_hostile_inputs_name_only_schema_fields(self):
		self.assertEqual(field_of("not json"), "arguments")
		self.assertEqual(field_of("[1]"), "arguments")
		self.assertEqual(field_of('{"q": "abc", "evil<script>": 1}'), "arguments")
		self.assertEqual(field_of("{}"), "q")
		self.assertEqual(field_of('{"q": "abcdefgh"}'), "q")
		self.assertEqual(field_of('{"q": "abc", "mode": "z"}'), "mode")
		self.assertEqual(field_of('{"q": "abc", "tags": ["a", "b", "c"]}'), "tags")
		self.assertEqual(field_of('{"q": "abc", "tags": [1]}'), "tags")
		self.assertEqual(field_of('{"q": "abc", "n": 11}'), "n")

	def test_oversized_json_is_rejected(self):
		raw = json.dumps({"q": "a" * (TOOL_ARGS_MAX_BYTES + 1)})
		self.assertEqual(field_of(raw), "arguments")
