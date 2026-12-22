"""Pure checks of proposed values. No Frappe import: testable without a site.

A proposed value is plain: text, number, yyyy-mm-dd. Rich text fields are converted when written, so the
text the user approves is the text that is stored."""

from __future__ import annotations

import datetime as dt
import html
import math
from typing import Final

COMMENT_MAX_CHARS: Final = 4_000
SHORT_MAX_CHARS: Final = 140
TEXT_MAX_CHARS: Final = 20_000
MAX_FIELDS: Final = 20

SHORT_TYPES: Final = frozenset({"Data", "Link", "Dynamic Link", "Select"})
LONG_TYPES: Final = frozenset(
	{"Small Text", "Text", "Long Text", "Text Editor", "Markdown Editor", "HTML Editor"}
)
RICH_TYPES: Final = frozenset({"Text Editor", "HTML Editor"})
INT_TYPES: Final = frozenset({"Int", "Long Int", "Check"})
FLOAT_TYPES: Final = frozenset({"Float", "Currency", "Percent", "Rating", "Duration"})
TEMPORAL: Final = {"Date": dt.date, "Datetime": dt.datetime, "Time": dt.time}
EDITABLE_TYPES: Final = SHORT_TYPES | LONG_TYPES | INT_TYPES | FLOAT_TYPES | frozenset(TEMPORAL)


class BadValue(ValueError):
	"""The value does not fit the field type."""


def has_placeholder(value: object) -> bool:
	"""Writing a redaction placeholder back would destroy the real value in the document."""
	if isinstance(value, str):
		return "[redacted" in value.lower()
	if isinstance(value, dict):
		return any(has_placeholder(v) for v in (*value.keys(), *value.values()))
	if isinstance(value, list | tuple):
		return any(has_placeholder(v) for v in value)
	return False


def _number(value: object, fieldtype: str) -> int | float:
	if fieldtype == "Check":
		if value in (0, 1):  # True and False compare equal to these
			return int(value)
		raise BadValue
	if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
		raise BadValue
	if fieldtype in INT_TYPES:
		if int(value) != value:
			raise BadValue
		return int(value)
	return float(value)


def _temporal(value: str, fieldtype: str) -> str:
	try:
		parsed = TEMPORAL[fieldtype].fromisoformat(value)
	except ValueError as exc:
		raise BadValue from exc
	if getattr(parsed, "tzinfo", None) is not None:
		raise BadValue
	return parsed.isoformat(" ") if fieldtype == "Datetime" else parsed.isoformat()


def coerce_input(value: object, fieldtype: str) -> object:
	"""A value typed into the approval card arrives as text: read numbers and checks from it. Anything
	that does not parse stays text and is refused by `normalize`."""
	if not isinstance(value, str) or fieldtype not in INT_TYPES | FLOAT_TYPES:
		return value
	text = value.strip()
	if not text:
		return ""
	if fieldtype == "Check":
		return {"0": 0, "1": 1, "false": 0, "true": 1}.get(text.lower(), value)
	try:
		return int(text) if fieldtype in INT_TYPES else float(text)
	except ValueError:
		return value


def normalize(value: object, fieldtype: str, options: str = "") -> str | int | float:
	"""The value as it is stored in the proposal. None and "" empty a field."""
	if fieldtype not in EDITABLE_TYPES:
		raise BadValue
	if value is None or value == "":
		return ""
	if fieldtype in INT_TYPES or fieldtype in FLOAT_TYPES:
		return _number(value, fieldtype)
	if not isinstance(value, str):
		raise BadValue
	if fieldtype in TEMPORAL:
		return _temporal(value, fieldtype)
	if len(value) > (SHORT_MAX_CHARS if fieldtype in SHORT_TYPES else TEXT_MAX_CHARS):
		raise BadValue
	if fieldtype == "Select" and value not in (options or "").split("\n"):
		raise BadValue
	return value


def as_html(text: str) -> str:
	"""Plain text as HTML: nothing the user read as text turns into markup (links, images, mentions)."""
	return html.escape(text).replace("\r\n", "\n").replace("\n", "<br>")


def stored(value: object, fieldtype: str) -> object:
	"""Proposal value to the value written into the document."""
	if fieldtype in RICH_TYPES and isinstance(value, str) and value:
		return as_html(value)
	if value == "" and (fieldtype in TEMPORAL or fieldtype in INT_TYPES | FLOAT_TYPES):
		return None if fieldtype in TEMPORAL else 0
	return value
