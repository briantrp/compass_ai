"""Tools that change data. They never run a handler: the registry turns a call into a proposal that a
person approves (`compass_ai.actions.service`)."""

from __future__ import annotations

from typing import Final

from compass_ai.actions.values import COMMENT_MAX_CHARS
from compass_ai.types import ToolSpec

_DOCTYPE = {"type": "string", "minLength": 1, "maxLength": 140}
_NAME = {"type": "string", "minLength": 1, "maxLength": 140}


def _spec(name: str, description: str, properties: dict) -> ToolSpec:
	schema = {
		"type": "object",
		"properties": properties,
		"required": list(properties),
		"additionalProperties": False,
	}
	return ToolSpec(name, description, schema, "", False, "compass", "compass")


WRITE_TOOLS: Final = (
	_spec(
		"add_comment",
		"Propose a comment on one document. The user has to approve it before it is saved.",
		{
			"doctype": _DOCTYPE,
			"name": _NAME,
			"text": {"type": "string", "minLength": 1, "maxLength": COMMENT_MAX_CHARS},
		},
	),
	_spec(
		"update_document",
		"Propose new values for named fields of one draft or non-submittable document. `changes` maps "
		"fieldname to plain value (dates yyyy-mm-dd, numbers as numbers). The user has to approve it.",
		{"doctype": _DOCTYPE, "name": _NAME, "changes": {"type": "object"}},
	),
	_spec(
		"create_draft",
		"Propose a new draft document. `values` maps fieldname to plain value; a child table is a list "
		"of up to 20 row objects, e.g. the items of an invoice. Take field and column names from "
		"describe_doctype. A Dynamic Link (party, reference_name) needs its type field in the same object. "
		"The user has to approve it.",
		{"doctype": _DOCTYPE, "values": {"type": "object"}},
	),
)
WRITE_TOOL_NAMES: Final = frozenset(s.name for s in WRITE_TOOLS)
