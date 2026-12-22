from __future__ import annotations

import frappe
from frappe.model.document import Document

# Same key shape as the chat service uses to stop a running stream.
STOP_KEY = "compass:stop:{name}"
STOP_TTL_SECONDS = 600


class CompassConversation(Document):
	def on_trash(self) -> None:
		# Running streams must notice the deletion, so flag them before the rows disappear.
		msg = frappe.qb.DocType("Compass Message")
		running = (
			frappe.qb.from_(msg)
			.select(msg.name)
			.where((msg.conversation == self.name) & (msg.status == "running"))
			.run(pluck="name")
		)
		for name in running:
			frappe.cache.set_value(STOP_KEY.format(name=name), 1, expires_in_sec=STOP_TTL_SECONDS)
		frappe.db.delete("Compass Action", {"conversation": self.name})
		frappe.db.delete("Compass Message", {"conversation": self.name})
