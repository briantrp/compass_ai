from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable

import frappe
from frappe import _
from frappe.model.document import Document

from compass_ai.audit import emit_settings_changes

TOOL_KEY = re.compile(r"^(tool|skill):[a-z][a-z0-9_]{0,59}:[a-z0-9][a-z0-9_-]{0,59}$")


def duplicates(keys: Iterable[str]) -> list[str]:
	"""Keys that occur more than once, in first-seen order."""
	counts = Counter(keys)
	return [key for key, count in counts.items() if count > 1]


def added(before: Iterable[tuple], after: Iterable[tuple]) -> list[tuple]:
	"""Keys in `after` that are not in `before`. Only these are content-checked, so a stale row
	(renamed field, removed DocType) never blocks an unrelated save."""
	known = set(before)
	return [key for key in after if key not in known]


def summary_doctype_problem(name: str, exists: bool, is_child: bool, is_single: bool) -> str | None:
	"""None, or one of: missing, child, single, compass."""
	if not exists:
		return "missing"
	if is_child:
		return "child"
	if is_single:
		return "single"
	if name.startswith("Compass "):
		return "compass"
	return None


def field_block_problem(doctype_exists: bool, field_type: str | None) -> str | None:
	"""None, or one of: no_doctype, no_field, password. `field_type` is None when the field is unknown."""
	if not doctype_exists:
		return "no_doctype"
	if field_type is None:
		return "no_field"
	if field_type == "Password":
		return "password"
	return None


class CompassSettings(Document):
	def validate(self) -> None:
		self._check_limits()
		self._check_provider_slots()
		before = self.get_doc_before_save()
		self._check_apps()
		self._check_summary_doctypes(before)
		self._check_field_blocks(before)
		self._check_tool_overrides(before)

	def _check_limits(self) -> None:
		if (self.retention_days or 0) < 1:
			frappe.throw(_("Retention must be at least 1 day."))
		if (self.audit_retention_days or 0) < 1:
			frappe.throw(_("Audit log retention must be at least 1 day."))
		if (self.daily_token_limit or 0) < 0:  # 0 means unlimited, see usage.check_budget
			frappe.throw(_("The daily token limit cannot be negative. 0 means no limit."))

	def _check_provider_slots(self) -> None:
		for slot, fieldname in (("chat", "chat_provider"), ("embedding", "embedding_provider")):
			name = self.get(fieldname)
			if name and frappe.db.get_value("Compass Provider", name, "kind") != slot:
				frappe.throw(_("Provider {0} is not a {1} provider.").format(name, slot))

	def _check_apps(self) -> None:
		for app in duplicates(row.app for row in self.apps):
			frappe.throw(_("App {0} is listed more than once.").format(app))

	def _rows_before(self, before: Document | None, table: str, attrs: tuple[str, ...]) -> list[tuple]:
		if before is None:
			return []
		return [tuple(row.get(a) for a in attrs) for row in before.get(table)]

	def _check_summary_doctypes(self, before: Document | None) -> None:
		for name in duplicates(row.document_type for row in self.summary_doctypes):
			frappe.throw(_("DocType {0} is listed more than once.").format(name))
		old = self._rows_before(before, "summary_doctypes", ("document_type",))
		new = added(old, [(row.document_type,) for row in self.summary_doctypes])
		messages = {
			"missing": _("DocType {0} does not exist."),
			"child": _("{0} is a child table and cannot be summarised."),
			"single": _("{0} is a single DocType and cannot be summarised."),
			"compass": _("{0} belongs to Compass and cannot be summarised."),
		}
		for (name,) in new:
			exists = bool(frappe.db.exists("DocType", name))
			meta = frappe.get_meta(name) if exists else None
			problem = summary_doctype_problem(
				name, exists, bool(meta and meta.istable), bool(meta and meta.issingle)
			)
			if problem:
				frappe.throw(messages[problem].format(name))

	def _check_field_blocks(self, before: Document | None) -> None:
		pairs = [(row.document_type, row.fieldname) for row in self.field_blocks]
		for dt, fn in duplicates(pairs):
			frappe.throw(_("Field {0}.{1} is listed more than once.").format(dt, fn))
		old = self._rows_before(before, "field_blocks", ("document_type", "fieldname"))
		for dt, fn in added(old, pairs):
			exists = bool(frappe.db.exists("DocType", dt))
			field = frappe.get_meta(dt).get_field(fn) if exists else None
			problem = field_block_problem(exists, field.fieldtype if field else None)
			if problem == "no_doctype":
				frappe.throw(_("DocType {0} does not exist.").format(dt))
			if problem == "no_field":
				frappe.throw(_("Field {1} does not exist on {0}.").format(dt, fn))
			if problem == "password":
				frappe.throw(
					_("{0}.{1} is a password field. Password fields are always blocked.").format(dt, fn)
				)

	def _check_tool_overrides(self, before: Document | None) -> None:
		keys = [row.tool_key for row in self.tool_overrides]
		for key in duplicates(keys):
			frappe.throw(_("Tool key {0} is listed more than once.").format(key))
		old = self._rows_before(before, "tool_overrides", ("tool_key",))
		for (key,) in added(old, [(k,) for k in keys]):
			if not TOOL_KEY.match(key or ""):
				frappe.throw(
					_("Tool key {0} is not valid. Use tool:<app>:<name> or skill:<app>:<name>.").format(key)
				)
		# only the tool registry knows which tools are read only
		from compass_ai.tools.registry import validate_overrides

		validate_overrides((row.tool_key, bool(row.enabled)) for row in self.tool_overrides)

	def on_update(self) -> None:
		before = self.get_doc_before_save()
		if before is not None:  # no baseline on the very first save
			emit_settings_changes(before, self)
