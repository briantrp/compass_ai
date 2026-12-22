from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from compass_ai.audit import emit_audit
from compass_ai.tools import registry

RESTRICTION_CHANGED = "RESTRICTION_CHANGED"
# target fields that carry a value, per restriction type; all others are cleared
TARGETS = {"Tool": ("tool",), "Write": ("document_type",), "Field": ("document_type", "fieldname")}
ALL_TARGETS = ("tool", "document_type", "fieldname")


class CompassRestriction(Document):
	def validate(self) -> None:
		wanted = TARGETS.get(self.restriction_type)
		if wanted is None:
			frappe.throw(_("Unknown restriction type."))
		for name in ALL_TARGETS:
			if name not in wanted:
				self.set(name, None)
			elif not self.get(name):
				frappe.throw(_("{0} is required.").format(_(self.meta.get_label(name))))
		self._check_target()
		self._check_duplicate()

	def _check_target(self) -> None:
		# a rule that names nothing would look like protection and protect nothing
		if self.restriction_type == "Tool":
			if self.tool not in registry.catalog():
				frappe.throw(_("Unknown tool: {0}").format(self.tool))
		elif self.restriction_type == "Field" and not frappe.get_meta(self.document_type).get_field(
			self.fieldname
		):
			frappe.throw(_("{0} has no field {1}.").format(self.document_type, self.fieldname))

	def _check_duplicate(self) -> None:
		filters = {name: self.get(name) or ("is", "not set") for name in ALL_TARGETS}
		filters |= {"role": self.role, "restriction_type": self.restriction_type}
		filters["name"] = ("!=", self.name or "")
		if frappe.db.exists("Compass Restriction", filters):
			frappe.throw(_("This restriction already exists."))

	def after_insert(self) -> None:
		self._audit("added")

	def on_update(self) -> None:
		if not self.flags.in_insert:
			self._audit("changed")

	def on_trash(self) -> None:
		self._audit("removed")

	def _audit(self, change: str) -> None:
		details = {name: self.get(name) for name in ("role", "restriction_type", *ALL_TARGETS)}
		emit_audit(RESTRICTION_CHANGED, "Compass Restriction", self.name, details | {"change": change})
