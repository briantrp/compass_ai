from __future__ import annotations

from dataclasses import asdict
from urllib.parse import urlencode

import frappe
from frappe import _
from frappe.translate import get_messages_for_boot

from compass_ai import frontend_assets
from compass_ai.boot import build_boot

no_cache = 1


def get_context(context) -> None:
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = login_redirect_target(frappe.request.path)
		raise frappe.Redirect
	manifest = frontend_assets.read_manifest(frontend_assets.manifest_path())
	entry = frontend_assets.page_entry(frappe.request.path)
	context.assets = frontend_assets.entry_assets(manifest, entry) if manifest else None
	context.payload = {"transport": build_transport(), "boot": build_boot_payload()}
	context.messages = get_messages_for_boot()
	context.title = page_title(frappe.request.path, entry) + " · " + _("Compass")


def page_title(path: str, entry: str) -> str:
	if path.startswith(frontend_assets.AGENTS_PATH_PREFIX):
		return _("Agents")
	return _("Settings") if entry == frontend_assets.MAIN_ENTRY else _("Chat")


def build_boot_payload() -> dict | None:
	"""Boot data for the SPA. A failure gives None, the SPA then shows the gate `boot_failed`."""
	try:
		return asdict(build_boot(frappe.session.user))
	except Exception:
		frappe.log_error(title="Compass page boot failed")
		return None


def login_redirect_target(path: str) -> str:
	return "/login?" + urlencode({"redirect-to": path})


def build_transport() -> dict[str, str | int | None]:
	had_token = bool(frappe.local.session.data.csrf_token)
	token = frappe.sessions.get_csrf_token()
	if not had_token:
		# a GET is rolled back at its end, the new token would be lost
		frappe.db.commit()  # nosemgrep: frappe-manual-commit
	return {
		"csrf_token": token,
		"site_name": frappe.local.site,
		"socketio_port": frappe.conf.socketio_port,
		"lang": frappe.local.lang,
		"first_name": first_name(frappe.session.user),
	}


def first_name(user: str) -> str:
	"""For the greeting only; empty when the user has none."""
	return frappe.db.get_value("User", user, "first_name") or ""
