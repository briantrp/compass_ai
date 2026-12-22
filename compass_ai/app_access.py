"""Per-app switch "Kai may read records of this app" (`Compass App Access.records_enabled`).

This gate is added to the normal Frappe permission checks, never instead of them. It sits in front of
every read path that puts document values into a prompt or a tool result: record tools, link
resolution, page context, conversation context and summary. It also applies to Administrator.
The switch for RAG (`rag_enabled`) is separate and only governs the search index.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

import frappe
from frappe.modules.utils import get_module_app

OWN_APP: Final = "compass_ai"
# A custom DocType (made on the site, not shipped by an app) sits in a module that Frappe owns, so the
# Frappe switch decides. A DocType whose app cannot be found and that is not custom is refused:
# unknown means closed.
FALLBACK_APP: Final = "frappe"


def decide(app: str | None, enabled_apps: Iterable[str]) -> bool:
	"""Pure rule. Compass has no switch for itself: its own DocTypes are blocked by name elsewhere."""
	if app is None:
		return False
	return app == OWN_APP or app in set(enabled_apps)


def app_of_doctype(doctype: str) -> str | None:
	meta = frappe.get_meta(doctype)  # an unknown DocType raises DoesNotExistError, as before
	try:
		return get_module_app(meta.module)
	except frappe.DoesNotExistError:
		return FALLBACK_APP if meta.custom else None


def records_apps() -> frozenset[str]:
	settings = frappe.get_cached_doc("Compass Settings")
	return frozenset(row.app for row in settings.get("apps") or [] if row.records_enabled)


def records_by_module() -> dict[str, object]:
	"""The same rule for the Desk, which knows the module of a DocType but not the switches.

	`modules` is keyed by the scrubbed module name. `custom` is the answer for a custom DocType whose
	module belongs to no app. For showing a button only: the server checks every request again.
	"""
	enabled = records_apps()
	return {
		"modules": {module: decide(app, enabled) for module, app in frappe.local.module_app.items()},
		"custom": decide(FALLBACK_APP, enabled),
	}


def app_records_allowed(doctype: str) -> bool:
	return decide(app_of_doctype(doctype), records_apps())


def require_app_records(doctype: str) -> None:
	"""Raises PermissionError, which callers map to the same answer as an unknown DocType."""
	if not app_records_allowed(doctype):
		raise frappe.PermissionError
