"""Admin actions behind `api/admin.py`: app list, provider test, private address approval."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from compass_ai.api.guards import coded
from compass_ai.audit import PROVIDER_PRIVATE_ADDRESS_APPROVED, emit_audit
from compass_ai.exceptions import EgressBlocked, ProviderError
from compass_ai.llm.client import connect
from compass_ai.llm.probe import classify, run_probe
from compass_ai.net import ensure_approvable
from compass_ai.providers import host_port
from compass_ai.types import ProviderConfig

MAX_APPS_LISTED = 200
OWN_APP = "compass_ai"


@dataclass(frozen=True, slots=True)
class AppItem:
	app: str
	title: str
	rag_enabled: bool
	records_enabled: bool
	installed: bool


@dataclass(frozen=True, slots=True)
class TestResult:
	__test__ = False  # not a test case for the runner

	ok: bool
	error_kind: str | None
	latency_ms: int
	dimension: int | None
	needs_reindex: bool


def build_app_items(
	installed: Sequence[str],
	rows: Mapping[str, bool],
	titles: Mapping[str, str],
	limit: int = MAX_APPS_LISTED,
	records: Mapping[str, bool] | None = None,
) -> list[AppItem]:
	"""Installed apps (without Compass itself) plus settings rows of apps that are gone, sorted, capped."""
	names = {a for a in installed if a != OWN_APP} | {a for a in (*rows, *(records or {})) if a != OWN_APP}
	installed_set = set(installed)
	records = records or {}
	items = [
		AppItem(
			a, titles.get(a) or a, bool(rows.get(a, False)), bool(records.get(a, False)), a in installed_set
		)
		for a in sorted(names)
	]
	return items[:limit]


def list_apps() -> list[AppItem]:
	settings = frappe.get_doc("Compass Settings")
	rows = {r.app: bool(r.rag_enabled) for r in settings.get("apps") or []}
	records = {r.app: bool(r.records_enabled) for r in settings.get("apps") or []}
	installed = frappe.get_installed_apps()
	titles = {}
	for app in installed:
		hooked = frappe.get_hooks("app_title", app_name=app)
		if hooked:
			titles[app] = hooked[0]
	return build_app_items(installed, rows, titles, records=records)


def embedding_signature(provider: str, model: str, dimension: int) -> str:
	return f"{provider}|{model}|{dimension}"


def needs_reindex(index_signature: str, current_signature: str) -> bool:
	return bool(index_signature) and index_signature != current_signature


def _config_of(doc: Document) -> ProviderConfig:
	# always the stored state: the form values of the admin never reach a test
	return ProviderConfig(
		name=doc.name,
		base_url=doc.base_url,
		model=doc.model,
		slot=doc.kind,
		api_key=doc.get_password("api_key", raise_exception=False) or "",
		allow_private=bool(doc.allow_private_address),
		approved_address=doc.approved_address or None,
		dimension=doc.embedding_dimension or None,
	)


def _probe(doc: Document) -> tuple[bool, str | None, int, int | None]:
	client = None
	try:
		client = connect(_config_of(doc))
		result = run_probe(client, doc.kind)
		return True, None, result.latency_ms, result.dimension
	except ProviderError as exc:
		return False, classify(exc), 0, None
	finally:
		if client is not None:
			client.close()


def _reindex_needed(doc: Document, dimension: int | None) -> bool:
	if doc.kind != "embedding" or not dimension:
		return False
	settings = frappe.get_doc("Compass Settings")
	if settings.embedding_provider != doc.name:
		return False
	current = embedding_signature(doc.name, doc.model, dimension)
	return needs_reindex(settings.index_signature or "", current)


def test_provider(name: str) -> TestResult:
	doc = frappe.get_doc("Compass Provider", name)
	doc.check_permission("write")
	ok, error_kind, latency_ms, dimension = _probe(doc)
	values = {
		"last_test_ok": int(ok),
		"last_test_at": now_datetime(),
		"last_test_error_kind": error_kind or "",
	}
	if ok and dimension:
		values["embedding_dimension"] = dimension
	# a test result is service state, not a configuration change: no on_update, no modified bump
	doc.db_set(values, update_modified=False)
	return TestResult(ok, error_kind, latency_ms, dimension, ok and _reindex_needed(doc, dimension))


def set_private_approval(name: str, address: str, approve: bool) -> dict:
	doc = frappe.get_doc("Compass Provider", name)
	doc.check_permission("write")
	if address != host_port(doc.base_url):
		frappe.throw(
			coded(
				"address_changed",
				_("The provider address changed. Reload the page and approve it again."),
			),
			frappe.ValidationError,
		)
	if approve:
		try:
			ensure_approvable(doc.base_url)
		except EgressBlocked:
			frappe.throw(
				coded("unsupported", _("This address can never be approved.")), frappe.ValidationError
			)
	doc.allow_private_address = int(approve)
	doc.approved_address = address if approve else ""
	# permlevel 1 fields are only writable here, behind the role check of the API method
	doc.flags.ignore_permlevel_for_fields = ["allow_private_address", "approved_address"]
	doc.save()
	emit_audit(
		PROVIDER_PRIVATE_ADDRESS_APPROVED,
		"Compass Provider",
		name,
		{"approved": approve, "address": address},
	)
	return {"provider": name, "approved": approve, "address": address}


def reset_approval_on_change(doc: Document) -> bool:
	"""Called from the controller validate: a changed address voids the approval and reports it."""
	old = doc.approved_address
	if not old or old == host_port(doc.base_url):
		return False
	doc.allow_private_address = 0
	doc.approved_address = ""
	emit_audit(
		PROVIDER_PRIVATE_ADDRESS_APPROVED, "Compass Provider", doc.name, {"approved": False, "address": old}
	)
	return True
