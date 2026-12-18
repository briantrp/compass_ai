"""get_activity: the timeline of one document (changes, comments, assignments) in short text.
Only fields the user may read appear in a change; links the user may not open are masked."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Final

import frappe
from frappe.core.doctype.comment.comment import get_document_comments
from frappe.utils import get_datetime, get_fullname, strip_html_tags

from compass_ai.constants import ACTIVITY_TEXT_MAX_CHARS
from compass_ai.field_rules import LINK_MASK, FieldMeta, clean_value
from compass_ai.tools.records import _link_ok, open_doctype
from compass_ai.types import HandlerReturn, ToolContext
from compass_ai.value_format import FORMATTED_TYPES, format_for_model, format_standard_datetime

DEFAULT_LIMIT: Final = 15
MAX_CHANGES_PER_VERSION: Final = 6
VALUE_MAX_CHARS: Final = 100
COMMENT_TYPES: Final = {"Comment": "comment", "Assigned": "assignment", "Assignment Completed": "assignment"}
EMPTY: Final = "(empty)"


def _value(raw: object, f: FieldMeta, user: str, memo: dict, readable: frozenset[str]) -> str:
	if raw in (None, ""):
		return EMPTY
	if f.fieldtype == "Link":
		return str(raw)[:VALUE_MAX_CHARS] if _link_ok(f.options, str(raw), user, memo) else LINK_MASK
	if f.fieldtype == "Dynamic Link":
		return LINK_MASK
	if f.fieldtype in FORMATTED_TYPES:
		return format_for_model(raw, f, frappe._dict(doctype=""), readable)[:VALUE_MAX_CHARS]
	return clean_value(raw, f.fieldtype, VALUE_MAX_CHARS) or EMPTY


def _version_text(data: dict, fields: dict[str, FieldMeta], user: str, memo: dict) -> str:
	readable = frozenset(n for n, f in fields.items() if f.fieldtype != "Table")
	parts = []
	for item in (data.get("changed") or [])[: MAX_CHANGES_PER_VERSION * 3]:
		if not (isinstance(item, list) and len(item) == 3 and item[0] in readable):
			continue
		f = fields[item[0]]
		parts.append(
			f"{f.label}: {_value(item[1], f, user, memo, readable)} to {_value(item[2], f, user, memo, readable)}"
		)
		if len(parts) >= MAX_CHANGES_PER_VERSION:
			break
	for key, verb in (("added", "added"), ("removed", "removed")):
		counts: dict[str, int] = {}
		for item in data.get(key) or []:
			if isinstance(item, list) and item and item[0] in fields:
				counts[item[0]] = counts.get(item[0], 0) + 1
		parts += [f"{fields[n].label}: {c} row(s) {verb}" for n, c in counts.items()]
	return "; ".join(parts)[:ACTIVITY_TEXT_MAX_CHARS]


def _versions(doctype: str, name: str, fields: dict, user: str, limit: int) -> list[tuple[Any, dict]]:
	# get_all: read on the document was checked by the caller; the Version DocType itself is system-only
	rows = frappe.get_all(
		"Version",
		filters={"ref_doctype": doctype, "docname": name},
		fields=["owner", "creation", "data"],
		order_by="creation desc",
		limit=limit,
	)
	memo: dict[tuple[str, str], bool] = {}
	out = []
	for r in rows:
		try:
			data = json.loads(r.data or "{}")
		except ValueError:
			continue
		text = _version_text(data, fields, user, memo) if isinstance(data, dict) else ""
		if text:
			out.append((r.creation, {"type": "change", "user": get_fullname(r.owner), "text": text}))
	return out


def _comments(doctype: str, name: str, user: str, limit: int) -> list[tuple[Any, dict]]:
	rows = get_document_comments(
		doctype,
		name,
		fields=["owner", "creation", "content", "comment_type"],
		comment_types=list(COMMENT_TYPES),
		user=user,
		limit=limit,
		order_by="creation desc",
	)
	return [
		(
			r.creation,
			{
				"type": COMMENT_TYPES.get(r.comment_type, "comment"),
				"user": get_fullname(r.owner),
				"text": strip_html_tags(r.content or "")[:ACTIVITY_TEXT_MAX_CHARS],
			},
		)
		for r in rows
	]


def get_activity(ctx: ToolContext, args: dict) -> HandlerReturn:
	doctype, name = args["doctype"], args["name"]
	meta, fmetas = open_doctype(doctype, ctx.user)
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	limit = args.get("limit", DEFAULT_LIMIT)
	fields = {f.fieldname: f for f in fmetas}
	events = [
		(doc.creation, {"type": "created", "user": get_fullname(doc.owner), "text": ""}),
		*_versions(doctype, doc.name, fields, ctx.user, limit),
		*_comments(doctype, doc.name, ctx.user, limit),
	]
	events.sort(key=lambda e: get_datetime(e[0]) or datetime.min, reverse=True)
	timeline = [{"when": format_standard_datetime(when), **event} for when, event in events[:limit]]
	label = doc.name  # not get_title(): it could read a field the user may not see
	ref = ctx.sources.add(doctype, doc.name, label)
	data: dict[str, Any] = {
		"doctype": doctype,
		"name": doc.name,
		"changes_tracked": bool(meta.track_changes),
		"events": timeline,
		"has_more": len(events) > limit,
	}
	if ref:
		data["source_n"] = ref.n
	return {
		"ok": True,
		"data": data,
		"sources": [{"doctype": doctype, "docname": doc.name, "label": label}],
	}
