from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from compass_ai.constants import MESSAGE_CONTENT_MAX_CHARS


class CompassMessage(Document):
	def validate(self) -> None:
		owner = frappe.db.get_value("Compass Conversation", self.conversation, "owner")
		if owner is None:
			frappe.throw(_("Conversation not found."), frappe.DoesNotExistError)
		# Frappe sets owner to the session user before validate.
		if self.owner != owner:
			frappe.throw(_("Not permitted"), frappe.PermissionError)
		if len(self.content or "") > MESSAGE_CONTENT_MAX_CHARS:
			# Clamp instead of throwing: a stream must never fail on length.
			self.content = self.content[:MESSAGE_CONTENT_MAX_CHARS]
