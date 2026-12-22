"""Provider helpers. P04 extends this file; P06 only needs `host_port`."""

from __future__ import annotations

from urllib.parse import urlparse

import frappe

from compass_ai.exceptions import AIOff
from compass_ai.redaction_options import current_options
from compass_ai.types import AIState, ProviderConfig, RagState, Slot

_DEFAULT_PORTS = {"http": 80, "https": 443}
# stored Compass Settings.rag_state -> derived value; "off" is decided by embedding_tested
_STORED_RAG: dict[str, RagState] = {
	"unavailable": "off_no_vector",
	"needs_reindex": "off_stale_index",
	# the old chunks stay searchable while a rebuild runs, so answers keep using them (partial results)
	"reindexing": "on",
	"ready": "on",
}


def host_port(url: str) -> str:
	"""Normalised `host:port` of a URL: lower case, default port by scheme, IPv6 in brackets.

	Returns an empty string when the URL has no host, so callers never compare against junk.
	"""
	parsed = urlparse(url.strip())
	host = (parsed.hostname or "").lower()
	if not host:
		return ""
	try:
		port = parsed.port
	except ValueError:
		return ""
	port = port or _DEFAULT_PORTS.get(parsed.scheme.lower(), 0)
	if ":" in host:
		host = f"[{host}]"
	return f"{host}:{port}"


def derive_state(
	*, enabled: bool, chat_provider: str | None, chat_tested: bool, stored_rag: str, embedding_tested: bool
) -> AIState:
	"""Pure derivation of design 5.1. kind: off_disabled, then off_no_provider, then off_untested, else active."""
	if not enabled:
		kind = "off_disabled"
	elif not chat_provider:
		kind = "off_no_provider"
	elif not chat_tested:
		kind = "off_untested"
	else:
		kind = "active"
	return AIState(kind=kind, rag=_derive_rag(kind, stored_rag, embedding_tested))


def _derive_rag(kind: str, stored_rag: str, embedding_tested: bool) -> RagState:
	if kind != "active":
		return "off_ai"
	mapped = _STORED_RAG.get(stored_rag)
	if mapped:
		return mapped
	return "off_no_app" if embedding_tested else "off_no_embedding"


def client(slot: Slot) -> ProviderConfig:
	"""Config of the provider chosen for `slot`, with the key from get_password. Raises AIOff("no_provider")."""
	name = frappe.get_cached_doc("Compass Settings").get(f"{slot}_provider")
	if not name:
		raise AIOff("no_provider")
	doc = frappe.get_doc("Compass Provider", name)
	return ProviderConfig(
		name=doc.name,
		base_url=doc.base_url,
		model=doc.model,
		slot=slot,
		api_key=doc.get_password("api_key", raise_exception=False) or "",
		allow_private=bool(doc.allow_private_address),
		approved_address=doc.approved_address or None,
		dimension=doc.embedding_dimension or None,
		redaction=current_options(),
	)


def _tested(name: str | None) -> bool:
	return bool(name) and bool(frappe.db.get_value("Compass Provider", name, "last_test_ok"))


def ai_state() -> AIState:
	"""Reads Compass Settings and the two test flags, calls derive_state. Nothing is cached."""
	settings = frappe.get_cached_doc("Compass Settings")
	chat, embedding = settings.chat_provider, settings.embedding_provider
	return derive_state(
		enabled=bool(settings.enabled),
		chat_provider=chat,
		chat_tested=_tested(chat),
		stored_rag=settings.rag_state or "off",
		embedding_tested=_tested(embedding),
	)


def rag_state() -> RagState:
	"""Derived value `ai_state().rag` (not the stored field `Compass Settings.rag_state`)."""
	return ai_state().rag


def rag_apps() -> frozenset[str]:
	"""Apps whose data may be indexed and retrieved (the admin switched RAG on per app)."""
	settings = frappe.get_cached_doc("Compass Settings")
	return frozenset(row.app for row in settings.get("apps") or [] if row.rag_enabled)
