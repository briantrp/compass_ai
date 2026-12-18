from __future__ import annotations

from frappe.model.document import Document


class CompassIndexState(Document):
	# Written only by compass_ai.rag.state with bound SQL; no controller logic on purpose.
	pass
