"""A write proposal. Rows are created and changed by `compass_ai.actions` only: a row written over the
generic REST API, the desk or a data import could show one change and execute another."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from compass_ai.actions.store import WRITE_FLAG


class CompassAction(Document):
	# db_insert and db_update, not validate: document flags can switch validation off
	def db_insert(self, *args, **kwargs):
		self._require_service()
		return super().db_insert(*args, **kwargs)

	def db_update(self, *args, **kwargs):
		self._require_service()
		return super().db_update(*args, **kwargs)

	def on_trash(self) -> None:
		self._require_service()

	def before_rename(self, *args, **kwargs) -> None:
		self._require_service()

	def _require_service(self) -> None:
		if not frappe.flags.get(WRITE_FLAG):
			frappe.throw(_("Compass records cannot be edited."), frappe.PermissionError)
