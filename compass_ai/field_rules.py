"""Pure rules for which fields a model may see. No Frappe import: testable without a site.

Allow-list only. A field type that is not named here never reaches a prompt, an index or a tool result.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Literal

AI_FIELDTYPES = frozenset(
	{
		"Data",
		"Small Text",
		"Text",
		"Long Text",
		"Text Editor",
		"Markdown Editor",
		"HTML Editor",
		"Select",
		"Int",
		"Long Int",
		"Float",
		"Currency",
		"Percent",
		"Check",
		"Date",
		"Datetime",
		"Time",
		"Duration",
		"Rating",
		"Read Only",
		"Link",
		"Dynamic Link",
		"Table",
	}
)
INDEXABLE_FIELDTYPES = frozenset(
	{"Data", "Small Text", "Text", "Long Text", "Text Editor", "Markdown Editor", "HTML Editor"}
)
# Data fields with these options hold bank or scan data, not prose
EXCLUDED_DATA_OPTIONS = frozenset({"IBAN", "Barcode"})
# goes to the model, not the UI (DD 5.10)
LINK_MASK = "(nicht zugänglich)"

_TEXT_TYPES = INDEXABLE_FIELDTYPES
_TAG_RE = re.compile(r"<[^>]*>")
_SPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class FieldMeta:
	fieldname: str
	label: str
	fieldtype: str
	options: str
	permlevel: int
	hidden: bool
	is_virtual: bool
	masked: bool
	# DocField.precision as Frappe stores it (a string such as "2", or empty)
	precision: str = ""


@dataclass(frozen=True, slots=True)
class FieldValue:
	fieldname: str
	label: str
	fieldtype: str
	value: str
	# unformatted number of a Currency field, so the model can add up what it reads
	raw: float | None = None


@dataclass(frozen=True, slots=True)
class TableValue:
	fieldname: str
	label: str
	rows: tuple[tuple[FieldValue, ...], ...]
	truncated: bool


@dataclass(frozen=True, slots=True)
class Snapshot:
	doctype: str
	name: str
	fields: tuple[FieldValue, ...]
	tables: tuple[TableValue, ...]


@dataclass(frozen=True, slots=True)
class FieldPath:
	kind: Literal["field", "child", "comment", "file"]
	table: str = ""
	row: int = 0
	fieldname: str = ""


def _plausible(f: FieldMeta, blocked: Collection[str]) -> bool:
	if f.hidden or f.is_virtual or f.masked or f.fieldname in blocked:
		return False
	return not (f.fieldtype == "Data" and f.options in EXCLUDED_DATA_OPTIONS)


def select_readable(
	fields: Sequence[FieldMeta], permitted: Collection[str], blocked: Collection[str]
) -> tuple[FieldMeta, ...]:
	"""Fields the user may read and the model may see. `permitted` already honours permlevel."""
	return tuple(
		f
		for f in fields
		if f.fieldtype in AI_FIELDTYPES and f.fieldname in permitted and _plausible(f, blocked)
	)


def select_indexable(fields: Sequence[FieldMeta], blocked: Collection[str]) -> tuple[FieldMeta, ...]:
	"""Text fields at permlevel 0 that may enter the index."""
	return tuple(
		f
		for f in fields
		if f.fieldtype in INDEXABLE_FIELDTYPES and f.permlevel == 0 and _plausible(f, blocked)
	)


def clean_value(value: object, fieldtype: str, max_chars: int | None) -> str:
	"""Plain text for the model: empty gives "", HTML removed, whitespace collapsed, capped."""
	if value is None or value == "":
		return ""
	if fieldtype == "Check":
		return "1" if value else "0"
	text = str(value)
	if fieldtype in _TEXT_TYPES:
		# strip_html_tags in Frappe is a regex too; kept local so this module stays pure
		text = _SPACE_RE.sub(" ", _TAG_RE.sub(" ", text)).strip()
	if max_chars is not None and len(text) > max_chars:
		text = text[:max_chars].rstrip() + "..."
	return text


def parse_field_path(path: str) -> FieldPath:
	"""`title`, `items.3.description`, `_comment:<name>`, `_file:<name>`."""
	if path.startswith("_comment:"):
		return FieldPath("comment", fieldname=path.split(":", 1)[1])
	if path.startswith("_file:"):
		return FieldPath("file", fieldname=path.split(":", 1)[1])
	parts = path.split(".")
	if len(parts) == 3 and parts[1].isdigit():
		return FieldPath("child", table=parts[0], row=int(parts[1]), fieldname=parts[2])
	return FieldPath("field", fieldname=path)
