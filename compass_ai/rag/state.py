"""Single source of truth for `Compass Settings.rag_state`, the index signature and the counters.

`derive_rag_state` is pure. Everything else reads facts and writes with bound SQL. Nothing here
commits: jobs and requests own their transaction.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Literal

import frappe

from compass_ai.rag import store

if TYPE_CHECKING:
	from frappe.model.document import Document

StoredRagState = Literal["off", "unavailable", "needs_reindex", "reindexing", "ready"]
SETTINGS = "Compass Settings"
STATE_DOCTYPE = "Compass Index State"

# Atomic counter row for several workers: no read-modify-write, floor at 0.
_BUMP = (
	"INSERT INTO `tabCompass Index State` (name, creation, modified, modified_by, owner, docstatus, idx, "
	"app, document_type, pending, failed, last_synced_at, last_error_kind) "
	"VALUES (%(name)s, %(now)s, %(now)s, 'Administrator', 'Administrator', 0, 0, %(app)s, %(dt)s, "
	"GREATEST(%(pending)s, 0), GREATEST(%(failed)s, 0), %(synced)s, %(kind)s) "
	"ON DUPLICATE KEY UPDATE pending = GREATEST(pending + %(pending)s, 0), "
	"failed = GREATEST(failed + %(failed)s, 0), modified = %(now)s, "
	"last_synced_at = IF(%(synced)s IS NULL, last_synced_at, "
	"GREATEST(COALESCE(last_synced_at, %(synced)s), %(synced)s)), "
	"last_error_kind = IF(%(kind)s = '', last_error_kind, %(kind)s)"
)
_SET_PENDING = (
	"INSERT INTO `tabCompass Index State` (name, creation, modified, modified_by, owner, docstatus, idx, "
	"app, document_type, pending, failed) "
	"VALUES (%(name)s, %(now)s, %(now)s, 'Administrator', 'Administrator', 0, 0, %(app)s, %(dt)s, "
	"GREATEST(%(pending)s, 0), 0) "
	"ON DUPLICATE KEY UPDATE pending = GREATEST(%(pending)s, 0), modified = %(now)s"
)


@dataclass(frozen=True, slots=True)
class RagFacts:
	vector_available: bool
	embedding_ok: bool  # provider set, last_test_ok = 1, embedding_dimension set
	apps_enabled: int
	stored_signature: str
	current_signature: str
	pending: int


def derive_rag_state(facts: RagFacts) -> StoredRagState:
	"""First matching rule wins: table in design 5.1."""
	if not facts.vector_available:
		return "unavailable"
	if not facts.embedding_ok or facts.apps_enabled < 1:
		return "off"
	if facts.stored_signature and facts.stored_signature != facts.current_signature:
		return "needs_reindex"
	if facts.pending > 0:
		return "reindexing"
	return "ready"


def _settings(settings: Document | None) -> Document:
	return settings or frappe.get_cached_doc(SETTINGS)


def _embedding_provider(settings: Document | None = None) -> dict | None:
	name = _settings(settings).get("embedding_provider")
	if not name or not frappe.db.table_exists("Compass Provider"):
		return None
	row = frappe.db.get_value(
		"Compass Provider", name, ["name", "model", "last_test_ok", "embedding_dimension"], as_dict=True
	)
	if not row or not row.last_test_ok or not row.embedding_dimension:
		return None
	return row


def current_signature(settings: Document | None = None) -> str:
	"""Empty without a tested embedding provider, else `<provider>|<model>|<dimension>`."""
	row = _embedding_provider(settings)
	if not row:
		return ""
	provider, model, dimension = row.name, row.model, row.embedding_dimension
	return f"{provider}|{model}|{dimension}"


def embedding_dimension(settings: Document | None = None) -> int | None:
	row = _embedding_provider(settings)
	return int(row.embedding_dimension) if row else None


def _pending_total() -> int:
	if not frappe.db.table_exists(STATE_DOCTYPE):
		return 0
	return int(frappe.db.sql("SELECT COALESCE(SUM(pending), 0) FROM `tabCompass Index State`")[0][0])


def gather_facts(settings: Document | None = None) -> RagFacts:
	doc = _settings(settings)
	return RagFacts(
		vector_available=bool(frappe.db.get_single_value(SETTINGS, "vector_available")),
		embedding_ok=_embedding_provider(doc) is not None,
		apps_enabled=sum(1 for row in doc.get("apps") or [] if row.rag_enabled),
		stored_signature=frappe.db.get_single_value(SETTINGS, "index_signature") or "",
		current_signature=current_signature(doc),
		pending=_pending_total(),
	)


def refresh_rag_state(settings: Document | None = None) -> StoredRagState:
	"""Derive and store. Writes only when the value changed, and never fires doc events."""
	new = derive_rag_state(gather_facts(settings))
	if new != (frappe.db.get_single_value(SETTINGS, "rag_state") or "off"):
		frappe.db.set_single_value(SETTINGS, "rag_state", new, update_modified=False)
	return new


def can_index() -> bool:
	return refresh_rag_state() not in ("off", "unavailable")


def set_index_signature(signature: str) -> None:
	frappe.db.set_single_value(SETTINGS, "index_signature", signature, update_modified=False)


def adopt_signature_if_empty() -> None:
	"""The first build adopts the current signature. An existing one is never overwritten."""
	if not frappe.db.get_single_value(SETTINGS, "index_signature"):
		signature = current_signature()
		if signature:
			set_index_signature(signature)


def _state_values(app: str, ref_doctype: str, **extra: object) -> dict[str, object]:
	return {"name": f"{app}|{ref_doctype}", "now": datetime.now(), "app": app, "dt": ref_doctype, **extra}


def bump(
	app: str,
	ref_doctype: str,
	*,
	pending: int = 0,
	failed: int = 0,
	synced: datetime | None = None,
	error_kind: str = "",
) -> None:
	"""Add deltas to the counter row (created when missing). `synced` only moves forward."""
	frappe.db.sql(
		_BUMP,
		_state_values(app, ref_doctype, pending=pending, failed=failed, synced=synced, kind=error_kind[:40]),
	)


def set_pending(app: str, ref_doctype: str, pending: int) -> None:
	frappe.db.sql(_SET_PENDING, _state_values(app, ref_doctype, pending=pending))
	refresh_rag_state()  # batch level call: the only counter change that can end `reindexing`


def delete_app_rows(app: str) -> None:
	frappe.db.delete(STATE_DOCTYPE, {"app": app})
	refresh_rag_state()


def delete_all_rows() -> None:
	frappe.db.delete(STATE_DOCTYPE)
	refresh_rag_state()


def on_migrate() -> None:
	"""after_migrate: probe VECTOR support, store it, derive the state."""
	ok = store.vector_available(force=True)
	frappe.db.set_single_value(SETTINGS, "vector_available", 1 if ok else 0, update_modified=False)
	refresh_rag_state()


def on_provider_update(doc: Document, method: str | None = None) -> None:
	settings = frappe.get_cached_doc(SETTINGS)
	if doc.name == settings.get("embedding_provider"):
		refresh_rag_state()


def on_settings_update(doc: Document, method: str | None = None) -> None:
	refresh_rag_state(doc)
