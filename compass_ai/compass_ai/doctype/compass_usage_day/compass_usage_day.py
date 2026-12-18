from __future__ import annotations

from frappe.model.document import Document


class CompassUsageDay(Document):
	# Written only by compass_ai.usage with bound SQL; the controller has no logic on purpose.
	pass
