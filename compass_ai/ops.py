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


def error_totals(rows: list[dict], key: str, today: str) -> dict[str, dict[str, int]]:
	"""Daily rows of `_grouped` folded into one entry per provider or tool."""
	totals: dict[str, dict[str, int]] = {}
	for row in rows:
		if not row[key]:
			continue
		entry = totals.setdefault(row[key], {"errors_today": 0, "errors_period": 0})
		entry["errors_period"] += cint(row["errors"])
		if str(row["date"]) == today:
			entry["errors_today"] += cint(row["errors"])
	return totals


def last_test(row: dict) -> bool | None:
	"""None: not tested since the last change of the provider, which is not a failed test."""
	if row["last_test_ok"]:
		return True
	return False if row["last_test_at"] else None


def provider_rows(configured: list[dict], totals: dict[str, dict[str, int]]) -> list[dict]:
	"""Every configured provider, then deleted ones that still have usage in the period (kind is empty)."""
	none = {"errors_today": 0, "errors_period": 0}
	rows = [
		{
			"provider": p["name"],
			"kind": p["kind"],
			"last_test_ok": last_test(p),
			**totals.get(p["name"], none),
		}
		for p in configured
	]
	known = {p["name"] for p in configured}
	rows += [
		{"provider": name, "kind": "", "last_test_ok": None, **totals[name]}
		for name in sorted(totals.keys() - known)
	]
	return rows


def _configured_providers() -> list[dict]:
	return frappe.get_list(
		"Compass Provider",
		fields=["name", "kind", "last_test_ok", "last_test_at"],
		order_by="name",
		limit_page_length=0,
	)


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
	today = nowdate()
	since = str(add_days(today, -(days - 1)))
	provider_errors = error_totals(_grouped(since, ["date", "provider"], False), "provider", today)
	tool_errors = error_totals(_grouped(since, ["date", "tool"], True), "tool", today)
	index, has_more = _index_page(start, page_length)
	return {
		"usage": [_clean(r) for r in _grouped(since, ["date"], False)],
		"providers": provider_rows(_configured_providers(), provider_errors),
		"tools": [{"tool": tool, **errors} for tool, errors in sorted(tool_errors.items())],
		"index": index,
		"index_has_more": has_more,
		"rag_state": frappe.db.get_single_value(SETTINGS, "rag_state") or "",
		"signature": state.current_signature(),
	}
