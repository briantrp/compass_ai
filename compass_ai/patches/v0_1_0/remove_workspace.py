from __future__ import annotations

import frappe


def execute() -> None:
	"""The Desk workspace only linked to /compass pages. The apps screen entry replaces it."""
	for name in frappe.get_all("Workspace", filters={"module": "Compass Ai"}, pluck="name"):
		frappe.delete_doc("Workspace", name, ignore_permissions=True, force=True)
