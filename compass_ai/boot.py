"""Boot data for the chat UI (API-06, page boot, desk boot). Data only: no key, no URL, no path."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any, Final
from urllib.parse import urlparse

import frappe

from compass_ai import app_access, frontend_assets, providers, usage
from compass_ai.api.guards import MAX_MESSAGE_CHARS
from compass_ai.constants import ROLE_ADMIN, ROLE_AGENT_BUILDER, ROLE_USER
from compass_ai.tools import registry
from compass_ai.types import BootData

# What leaves the site towards the provider; codes only, the UI translates them
DATA_KINDS: Final = ("question", "document_excerpts", "tool_results")


def _provider(settings) -> dict[str, str]:
	name = settings.chat_provider
	# plain db read: the client factory would decrypt the key
	row = frappe.db.get_value("Compass Provider", name, ["base_url", "model"], as_dict=True)
	if not row:
		return {}
	return {"label": name, "model": row.model or "", "host": urlparse(row.base_url or "").hostname or ""}


def _chat_providers(provider: dict[str, str] | None) -> tuple[dict[str, str], ...]:
	if not provider:
		return ()
	return ({"name": provider["label"], "label": provider["label"], "model": provider["model"]},)


def _summary_blocked(settings) -> tuple[str, ...]:
	# Summaries are on for every DocType except these; the list holds no data of a user
	return tuple(
		dict.fromkeys(
			row.document_type for row in settings.get("summary_doctypes") or [] if row.document_type
		)
	)


def build_boot(user: str, *, with_limit: bool = True) -> BootData:
	roles = set(frappe.get_roles(user))
	access = {
		"user": ROLE_USER in roles,
		"admin": ROLE_ADMIN in roles,
		"builder": ROLE_AGENT_BUILDER in roles,
	}
	state = providers.ai_state()
	can_chat = access["user"] and state.kind == "active"
	settings = frappe.get_cached_doc("Compass Settings")
	provider = _provider(settings) or None if can_chat else None
	return BootData(
		access=access,
		ai_state=state.kind,
		rag=state.rag,
		can_chat=can_chat,
		bubble_allowed=can_chat,
		max_message_chars=MAX_MESSAGE_CHARS,
		provider=provider,
		data_kinds=DATA_KINDS,
		summary_blocked_doctypes=_summary_blocked(settings),
		limit=usage.daily_limit(user) if with_limit and access["user"] else None,
		chat_providers=_chat_providers(provider),
		writes_enabled=registry.writes_enabled(),
	)


def desk_boot(user: str, *, include_limit: bool = False) -> dict[str, Any]:
	"""Boot data for the desk launcher: only what the bubble needs, no counters (PERF-03)."""
	off: dict[str, Any] = {"bubble_allowed": False}
	data = build_boot(user, with_limit=include_limit)
	if not data.access["user"] or data.ai_state != "active":
		return off
	assets = frontend_assets.desk_assets(frontend_assets.read_manifest(frontend_assets.manifest_path()))
	if assets is None:
		return off
	return {**asdict(data), "assets": asdict(assets), "records": app_access.records_by_module()}


def boot_session(bootinfo: frappe._dict) -> None:
	"""Hook `boot_session`: runs on every desk page load, so it must never raise (NEW-28)."""
	try:
		bootinfo.compass = desk_boot(frappe.session.user)
	except Exception:
		# the desk must not fail because of Compass; the bubble just stays away
		frappe.log_error(title="Compass desk boot failed")
		bootinfo.compass = {"bubble_allowed": False}


def can_see_app() -> bool:
	"""Apps screen entry (PERM-01): only users with the Compass User role see it."""
	return ROLE_USER in frappe.get_roles()
