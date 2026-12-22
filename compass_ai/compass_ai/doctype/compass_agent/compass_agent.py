"""The rules live here so that the REST API cannot go around compass_ai.api.agents."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, now_datetime

from compass_ai.agents import common, eligibility
from compass_ai.audit import emit_audit
from compass_ai.guardrails import redact
from compass_ai.redaction_options import current_options
from compass_ai.tools import registry

AUDITED = ("title", "instructions", "tools", "schedule", "enabled")


class CompassAgent(Document):
	def validate(self) -> None:
		self._check_owner()
		self._check_texts()
		self._check_tools()
		self._check_schedule()

	def after_insert(self) -> None:
		emit_audit(common.AGENT_CREATED, common.AGENT, self.name, {"enabled": bool(self.enabled)})

	def on_update(self) -> None:
		if self.flags.in_insert:
			return
		changed = [name for name in AUDITED if self._changed(name)]
		if changed:
			details = {"fields": changed, "enabled": bool(self.enabled)}
			emit_audit(common.AGENT_CHANGED, common.AGENT, self.name, details)

	def on_trash(self) -> None:
		# no link check for the runs: proposals keep pointing at them and stay decidable
		frappe.db.delete(common.RUN, {"agent": self.name})
		emit_audit(common.AGENT_DELETED, common.AGENT, self.name)

	def _changed(self, fieldname: str) -> bool:
		before = self.get_doc_before_save()
		if before is None:
			return False
		if fieldname == "tools":
			return [r.tool_name for r in before.tools] != [r.tool_name for r in self.tools]
		if fieldname == "enabled":
			return cint(before.enabled) != cint(self.enabled)
		return before.get(fieldname) != self.get(fieldname)

	def _check_owner(self) -> None:
		# the agent runs as its owner, so nobody else may decide what it does
		if not self.is_new() and frappe.db.get_value(common.AGENT, self.name, "owner") != frappe.session.user:
			frappe.throw(_("Not permitted"), frappe.PermissionError)

	def _check_texts(self) -> None:
		self.title = (self.title or "").strip()
		self.instructions = (self.instructions or "").strip()
		if not self.title or not self.instructions:
			frappe.throw(_("An agent needs a title and instructions."))
		if len(self.instructions) > common.INSTRUCTIONS_MAX_CHARS:
			frappe.throw(_("The instructions are too long."))
		# same rule as chat questions: a raw secret is never stored
		self.instructions = redact(self.instructions, current_options()).text

	def _check_tools(self) -> None:
		names = [row.tool_name for row in self.tools]
		if len(names) != len(set(names)):
			frappe.throw(_("A tool is listed twice."))
		unknown = sorted(set(names) - set(registry.catalog()))
		if unknown:
			frappe.throw(_("Unknown tool: {0}").format(frappe.utils.escape_html(unknown[0])))

	def _check_schedule(self) -> None:
		if self.schedule not in common.INTERVALS:
			frappe.throw(_("The schedule must be hourly, daily or weekly."))
		if not cint(self.enabled):
			return
		if eligibility.stop_reason(self.owner or frappe.session.user):
			frappe.throw(_("The owner of this agent may not run agents."))
		self.stopped_reason = ""
		if self.is_new() or self._changed("enabled") or self._changed("schedule"):
			self.next_run_on = now_datetime()
