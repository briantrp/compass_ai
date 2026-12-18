"""Mini validator for tool arguments. Model output is hostile: errors name only schema fields."""

from __future__ import annotations

import json

from compass_ai.constants import TOOL_ARGS_MAX_BYTES

SCALARS = {"string": str, "integer": int, "number": (int, float), "boolean": bool}


class ToolArgError(Exception):
	def __init__(self, field: str = "arguments") -> None:
		super().__init__(field)
		self.field = field


def _is_type(value: object, kind: str) -> bool:
	if kind == "boolean":
		return isinstance(value, bool)
	if isinstance(value, bool):  # bool is an int in Python
		return False
	if kind == "object":
		return isinstance(value, dict)
	if kind == "array":
		return isinstance(value, list)
	return isinstance(value, SCALARS[kind])


def _check_value(name: str, value: object, spec: dict) -> None:
	kind = spec.get("type", "string")
	if kind not in SCALARS and kind not in ("array", "object"):
		raise ToolArgError(name)
	if not _is_type(value, kind):
		raise ToolArgError(name)
	if kind == "string":
		assert isinstance(value, str)
		if len(value) < spec.get("minLength", 0) or len(value) > spec.get("maxLength", 10**9):
			raise ToolArgError(name)
	if kind in ("integer", "number"):
		if value < spec.get("minimum", value) or value > spec.get("maximum", value):  # type: ignore[operator]
			raise ToolArgError(name)
	if "enum" in spec and value not in spec["enum"]:
		raise ToolArgError(name)
	if kind == "array":
		assert isinstance(value, list)
		if len(value) > spec.get("maxItems", 10**9):
			raise ToolArgError(name)
		item = spec.get("items")
		if item is not None:
			for element in value:
				_check_value(name, element, item)


def parse_arguments(raw: str, schema: dict) -> dict:
	if len(raw.encode("utf-8", "replace")) > TOOL_ARGS_MAX_BYTES:
		raise ToolArgError("arguments")
	try:
		args = json.loads(raw) if raw.strip() else {}
	except ValueError as exc:
		raise ToolArgError("arguments") from exc
	if not isinstance(args, dict):
		raise ToolArgError("arguments")
	props = schema.get("properties", {})
	if schema.get("additionalProperties") is False and set(args) - set(props):
		raise ToolArgError("arguments")
	for name in schema.get("required", []):
		if name not in args:
			raise ToolArgError(name)
	for name, value in args.items():
		if name in props:
			_check_value(name, value, props[name])
	return args
