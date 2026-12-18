"""Operations view for admins (counters, index state) and the confirmed index rebuild."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.query_builder.functions import Sum
from frappe.utils import add_days, cint, flt, nowdate

from compass_ai.rag import state

SETTINGS = "Compass Settings"
USAGE = "Compass Usage Day"
MAX_DAYS = 90
MAX_PAGE = 200
REBUILD_JOB_ID = "compass_rebuild"


def clamp(value: int, low: int, high: int) -> int:
	return max(low, min(int(value), high))


def request_reindex(signature: str) -> None:
	"""Queue the rebuild only for the signature the admin saw and only while the index needs one."""
	if frappe.db.get_single_value(SETTINGS, "rag_state") != "needs_reindex":
		frappe.throw(
			"stale_signature: " + _("The index does not need a rebuild right now."), frappe.ValidationError
		)
	if signature != state.current_signature():
		frappe.throw(
			"stale_signature: " + _("The embedding settings changed. Reload the page and confirm again."),
			frappe.ValidationError,
		)
	frappe.db.set_single_value(SETTINGS, "rag_state", "reindexing", update_modified=False)
	# After commit, otherwise the job may start before rag_state is stored. rebuild() re-checks itself.
	frappe.enqueue(
		"compass_ai.rag.indexer.rebuild",
		queue="default",
		timeout=1500,
		job_id=REBUILD_JOB_ID,
		deduplicate=True,
		enqueue_after_commit=True,
	)


def _grouped(since: str, group: list[str], where_tool: bool) -> list[dict]:
	"""Sum rows only (`user == ''`). Provider rows have no tool, tool-error rows carry a tool."""
	ud = frappe.qb.DocType(USAGE)
	cols = [getattr(ud, c) for c in group]
	query = frappe.qb.from_(ud).select(*cols)
	if where_tool:
		query = query.select(Sum(ud.errors).as_("errors")).where(ud.tool != "")
	else:
		query = query.select(
			Sum(ud.tokens_in).as_("tokens_in"),
			Sum(ud.tokens_out).as_("tokens_out"),
			Sum(ud.cost).as_("cost"),
			Sum(ud.errors).as_("errors"),
		).where(ud.tool == "")
	query = query.where((ud.user == "") & (ud.date >= since)).groupby(*cols).orderby(ud.date)
	return query.run(as_dict=True)


def _clean(row: dict) -> dict:
	out = dict(row)
	out["date"] = str(out["date"])
	for key in ("tokens_in", "tokens_out", "errors"):
		if key in out:
			out[key] = cint(out[key])
	if "cost" in out:
		out["cost"] = flt(out["cost"])  # Decimal from SUM is not JSON friendly
	return out


def _index_page(start: int, page_length: int) -> tuple[list[dict], bool]:
	rows = frappe.get_list(
		"Compass Index State",
		fields=["app", "document_type", "pending", "failed", "last_synced_at", "last_error_kind"],
		order_by="app, document_type",
		limit_start=start,
		limit_page_length=page_length + 1,
	)
	has_more = len(rows) > page_length
	items = [
		{
			"app": r.app,
			"doctype": r.document_type,
			"pending": cint(r.pending),
			"failed": cint(r.failed),
			"last_synced_at": str(r.last_synced_at) if r.last_synced_at else None,
			"last_error_kind": r.last_error_kind or "",
		}
		for r in rows[:page_length]
	]
	return items, has_more


def overview(days: int, start: int, page_length: int) -> dict[str, object]:
	days = clamp(days, 1, MAX_DAYS)
	start = max(int(start or 0), 0)
	page_length = clamp(page_length, 1, MAX_PAGE)
	since = str(add_days(nowdate(), -(days - 1)))
	index, has_more = _index_page(start, page_length)
	return {
		"usage": [_clean(r) for r in _grouped(since, ["date"], False)],
		"providers": [_clean(r) for r in _grouped(since, ["date", "provider"], False) if r["provider"]],
		"tools": [_clean(r) for r in _grouped(since, ["date", "tool"], True)],
		"index": index,
		"index_has_more": has_more,
		"rag_state": frappe.db.get_single_value(SETTINGS, "rag_state") or "",
		"signature": state.current_signature(),
	}
