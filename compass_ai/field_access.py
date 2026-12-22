"""Frappe edge of the field rules: the one place that decides what a model may see of a document."""

from __future__ import annotations

import frappe

from compass_ai import restrictions
from compass_ai.app_access import app_records_allowed, require_app_records
from compass_ai.constants import FIELD_VALUE_MAX_CHARS, MAX_CHILD_ROWS
from compass_ai.field_rules import (
	LINK_MASK,
	FieldMeta,
	FieldValue,
	Snapshot,
	TableValue,
	clean_value,
	parse_field_path,
	select_indexable,
	select_readable,
)
from compass_ai.types import Chunk
from compass_ai.value_format import FORMATTED_TYPES, currency_raw, format_for_model


def blocks(user: str = "") -> frozenset[tuple[str, str]]:
	"""Admin block list as (doctype, fieldname), plus the fields restricted for `user` if one is named.
	Configuration only, never returned to a user."""
	settings = frappe.get_cached_doc("Compass Settings")
	everyone = frozenset((row.document_type, row.fieldname) for row in settings.get("field_blocks") or [])
	return everyone | restrictions.denied_pairs(user) if user else everyone


def _field_metas(doctype: str, masked: frozenset[str] | None = None) -> tuple[FieldMeta, ...]:
	"""`masked` None means: take the mask from the field definition (system context, no session)."""
	return tuple(
		FieldMeta(
			fieldname=df.fieldname,
			label=df.label or df.fieldname,
			fieldtype=df.fieldtype,
			options=df.options or "",
			permlevel=df.permlevel or 0,
			hidden=bool(df.hidden),
			is_virtual=bool(df.get("is_virtual")),
			masked=bool(df.get("mask")) if masked is None else df.fieldname in masked,
			precision=str(df.precision or ""),
		)
		for df in frappe.get_meta(doctype).fields
	)


def _blocked_for(doctype: str, all_blocks: frozenset[tuple[str, str]]) -> set[str]:
	return {fn for (dt, fn) in all_blocks if dt == doctype}


def readable_fields(doctype: str, user: str, parenttype: str | None = None) -> tuple[FieldMeta, ...]:
	meta = frappe.get_meta(doctype)
	permitted = set(meta.get_permitted_fieldnames(parenttype=parenttype, user=user))
	# Frappe leaves Table fields out of that list, so apply the same permlevel rule to them here
	levels = set(meta.get_permlevel_access("read", parenttype, user=user))
	permitted |= {df.fieldname for df in meta.get_table_fields() if (df.permlevel or 0) in levels}
	masked = frozenset(df.fieldname for df in meta.get_masked_fields(parenttype=parenttype))
	metas = _field_metas(doctype, masked)
	return select_readable(metas, permitted, _blocked_for(doctype, blocks(user)))


def _link_allowed(target: str, value: str, user: str, memo: dict[tuple[str, str], bool]) -> bool:
	key = (target, value)
	if key not in memo:
		try:
			memo[key] = app_records_allowed(target) and bool(
				frappe.has_permission(target, "read", doc=value, user=user)
			)
		except frappe.DoesNotExistError:
			memo[key] = False
	return memo[key]


def _value(
	doc, f: FieldMeta, user: str, memo: dict[tuple[str, str], bool], readable: frozenset[str]
) -> FieldValue | None:
	raw = doc.get(f.fieldname)
	if f.fieldtype in ("Link", "Dynamic Link"):
		if raw in (None, ""):
			return None
		target = f.options if f.fieldtype == "Link" else doc.get(f.options)
		ok = bool(target) and _link_allowed(target, str(raw), user, memo)
		return FieldValue(f.fieldname, f.label, f.fieldtype, str(raw) if ok else LINK_MASK)
	if f.fieldtype in FORMATTED_TYPES:
		text = format_for_model(raw, f, doc, readable)
		return FieldValue(f.fieldname, f.label, f.fieldtype, text, currency_raw(raw, f)) if text else None
	text = clean_value(raw, f.fieldtype, FIELD_VALUE_MAX_CHARS)
	return FieldValue(f.fieldname, f.label, f.fieldtype, text) if text else None


def _withhold(doc, doctype: str, user: str) -> None:
	"""Empty the blocked and restricted values of this copy, so nothing derived from them (a currency
	symbol, the target of a dynamic link) reaches the model either."""
	closed = blocks(user)
	for fieldname in _blocked_for(doctype, closed):
		doc.set(fieldname, [] if isinstance(doc.get(fieldname), list) else None)
	for table in frappe.get_meta(doctype).get_table_fields():
		denied = _blocked_for(table.options, closed)
		for row in doc.get(table.fieldname) or []:
			for fieldname in denied:
				row.set(fieldname, None)


def snapshot(doctype: str, name: str, user: str, memo: dict[tuple[str, str], bool] | None = None) -> Snapshot:
	"""Readable view of one document for `user`. Raises if the user may not read it."""
	# masks and permlevel access in Frappe hang on the session, so the caller must run as the user
	if user != frappe.session.user:
		raise frappe.PermissionError
	require_app_records(doctype)  # the one gate for tools, page context, conversation context, summary
	memo = {} if memo is None else memo
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	doc = doc.copy_with_fieldlevel_read_permissions()
	_withhold(doc, doctype, user)
	fields: list[FieldValue] = []
	tables: list[TableValue] = []
	own = readable_fields(doctype, user)
	names = frozenset(f.fieldname for f in own)
	for f in own:
		if f.fieldtype == "Table":
			table = _table(doc, f, doctype, user, memo, names)
			if table:
				tables.append(table)
			continue
		fv = _value(doc, f, user, memo, names)
		if fv:
			fields.append(fv)
	return Snapshot(doctype, name, tuple(fields), tuple(tables))


def _table(
	doc, f: FieldMeta, parenttype: str, user: str, memo, parent_names: frozenset[str]
) -> TableValue | None:
	rows_all = doc.get(f.fieldname) or []
	if not rows_all:
		return None
	child_fields = tuple(
		c for c in readable_fields(f.options, user, parenttype=parenttype) if c.fieldtype != "Table"
	)
	rows = []
	for row in rows_all[:MAX_CHILD_ROWS]:
		values = tuple(v for c in child_fields if (v := _value(row, c, user, memo, parent_names)))
		if values:
			rows.append(values)
	return TableValue(f.fieldname, f.label, tuple(rows), len(rows_all) > MAX_CHILD_ROWS)


def as_text(snap: Snapshot) -> str:
	lines = [f"{snap.doctype} {snap.name}"]
	lines += [f"{v.label}: {v.value}" for v in snap.fields]
	for table in snap.tables:
		lines.append(f"{table.label}:")
		lines += ["- " + "; ".join(f"{v.label}: {v.value}" for v in row) for row in table.rows]
		if table.truncated:
			lines.append("- ...")
	return "\n".join(lines)


def _indexable_tables(doctype: str, all_blocks: frozenset[tuple[str, str]]) -> dict[str, str]:
	"""Table field to child DocType. A blocked, hidden or higher-level table closes all of its rows."""
	metas = _field_metas(doctype)
	level_zero = {f.fieldname for f in metas if f.permlevel == 0}
	open_fields = select_readable(metas, level_zero, _blocked_for(doctype, all_blocks))
	return {f.fieldname: f.options for f in open_fields if f.fieldtype == "Table"}


def indexable_texts(doc) -> list[tuple[str, str]]:
	"""(path, text) for the index. System context: permlevel 0 only, mask taken from the field definition."""
	all_blocks = blocks()
	out: list[tuple[str, str]] = []
	blocked = _blocked_for(doc.doctype, all_blocks)
	for f in select_indexable(_field_metas(doc.doctype), blocked):
		text = clean_value(doc.get(f.fieldname), f.fieldtype, None)
		if text:
			out.append((f.fieldname, text))
	for table, child in _indexable_tables(doc.doctype, all_blocks).items():
		child_fields = select_indexable(_field_metas(child), _blocked_for(child, all_blocks))
		for idx, row in enumerate((doc.get(table) or [])[:MAX_CHILD_ROWS], start=1):
			for f in child_fields:
				text = clean_value(row.get(f.fieldname), f.fieldtype, None)
				if text:
					out.append((f"{table}.{idx}.{f.fieldname}", text))
	return out


def _field_still_ok(doctype: str, fieldname: str, all_blocks: frozenset[tuple[str, str]]) -> bool:
	if not frappe.db.exists("DocType", doctype):
		return False
	allowed = select_indexable(_field_metas(doctype), _blocked_for(doctype, all_blocks))
	return any(f.fieldname == fieldname for f in allowed)


def chunk_still_allowed(chunk: Chunk, blocks: frozenset[tuple[str, str]], apps: frozenset[str]) -> bool:
	"""Re-check a stored chunk against today's settings and schema before it reaches a prompt."""
	if chunk.app not in apps:
		return False
	path = parse_field_path(chunk.field)
	if path.kind in ("comment", "file"):
		return True
	if not frappe.db.exists("DocType", chunk.doctype):
		return False
	if path.kind == "field":
		return _field_still_ok(chunk.doctype, path.fieldname, blocks)
	child = _indexable_tables(chunk.doctype, blocks).get(path.table)
	return child is not None and _field_still_ok(child, path.fieldname, blocks)
