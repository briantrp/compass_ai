from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document


class CompassAuditEvent(Document):
	"""Written by the built-in sink only. Never changed. Deleted by retention only."""

	def before_insert(self) -> None:
		if not self.flags.from_audit_sink:
			frappe.throw(_("Audit events are written by Compass only."), frappe.PermissionError)

	def validate(self) -> None:
		if not self.is_new():
			frappe.throw(_("Audit events cannot be changed."), frappe.PermissionError)

	def before_rename(self, old: str, new: str, merge: bool = False) -> None:
		frappe.throw(_("Audit events cannot be changed."), frappe.PermissionError)

	def on_trash(self) -> None:
		frappe.throw(_("Audit events are deleted by retention only."), frappe.PermissionError)
