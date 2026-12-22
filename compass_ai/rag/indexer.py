"""Fills and maintains the vector index. Runs as the system, rights are applied at question time (P13).

Only background jobs call `index_document`: it reads documents without a permission check on purpose.
What may enter the index is decided by `field_access.indexable_texts` and the app switches.
"""

from __future__ import annotations

import hashlib
import time
from typing import TYPE_CHECKING

import frappe
from frappe.utils import now_datetime

from compass_ai import providers, usage
from compass_ai.constants import (
	EMBED_BATCH,
	INDEX_BATCH_DOCS,
	MAX_CHUNKS_PER_DOC,
	RECONCILE_MAX_DOCS,
)
from compass_ai.exceptions import ProviderError, RagStoreError
from compass_ai.field_access import indexable_texts
from compass_ai.guardrails import redact
from compass_ai.llm.client import connect
from compass_ai.rag import extra_texts, housekeeping, sources, state, store
from compass_ai.rag.chunker import chunk_text
from compass_ai.redaction_options import current_options
from compass_ai.types import Chunk

if TYPE_CHECKING:
	from frappe.model.document import Document

BATCH_TIME_BUDGET_S = 1200
RECONCILE_CURSOR_KEY = housekeeping.RECONCILE_CURSOR_KEY
JOB_TIMEOUT_S = 1500
_STATE_DT = state.STATE_DOCTYPE


def _log() -> object:
	return frappe.logger("compass_ai")


def _target_of(doc: Document) -> tuple[str, str] | None:
	mapping = sources.indexed_doctypes()  # the one cache access of the handler
	if doc.doctype in mapping:
		return doc.doctype, doc.name
	if doc.doctype == "Comment" and doc.get("comment_type") == "Comment":
		ref = doc.get("reference_doctype")
		return (ref, doc.get("reference_name")) if ref in mapping else None
	if doc.doctype == "File":
		ref = doc.get("attached_to_doctype")
		if ref in mapping and sources.attachments_enabled(mapping[ref]) and doc.get("attached_to_name"):
			return ref, doc.attached_to_name
	return None


def on_doc_update(doc: Document, method: str | None = None) -> None:
	if frappe.flags.in_migrate or frappe.flags.in_install or frappe.flags.in_import:
		return
	try:
		target = _target_of(doc)
		if target is not None:
			frappe.enqueue(
				"compass_ai.rag.indexer.index_document",
				queue="short",
				job_id=f"compass_idx:{target[0]}:{target[1]}",
				deduplicate=True,
				enqueue_after_commit=True,
				doctype=target[0],
				name=target[1],
			)
	except Exception:  # saving the source document must never fail because of Compass
		_log().exception("index enqueue failed doctype=%s", doc.doctype)


def _wanted_chunks(app: str, doc: Document) -> dict[str, Chunk]:
	texts = list(indexable_texts(doc))
	texts += extra_texts.comment_texts(doc.doctype, doc.name)
	if sources.attachments_enabled(app):
		texts += extra_texts.file_texts(doc.doctype, doc.name)
	wanted: dict[str, Chunk] = {}
	redaction = current_options()
	for path, text in texts:
		for part in chunk_text(redact(text, redaction).text):
			if len(wanted) >= MAX_CHUNKS_PER_DOC:  # over all fields, not per field
				return wanted
			digest = hashlib.sha256(part.encode()).hexdigest()
			key = f"{app}|{doc.doctype}|{doc.name}|{path}|{digest}"
			name = hashlib.sha1(key.encode()).hexdigest()  # noqa: S324 (identity, not security)
			wanted[name] = Chunk(name, app, doc.doctype, doc.name, path, digest, part)
	return wanted


def _embed(doctype: str, chunks: list[Chunk]) -> list[list[float]]:
	if not chunks:
		return []
	config = providers.client("embedding")
	client = connect(config)
	vectors: list[list[float]] = []
	try:
		for i in range(0, len(chunks), EMBED_BATCH):
			batch = chunks[i : i + EMBED_BATCH]
			texts = [f"{doctype} / {housekeeping.label(doctype, c.field)}\n{c.content}" for c in batch]
			got = client.embed(texts)
			if len(got) != len(batch):
				raise ProviderError("count mismatch", kind="bad_response")
			vectors += got
			usage.record("", config.name, usage.estimate_tokens(sum(len(t) for t in texts)), 0)
	finally:
		client.close()
	return vectors


def _index_one(app: str, doctype: str, name: str) -> None:
	started = now_datetime()
	if not frappe.db.exists(doctype, name):
		store.delete_doc(doctype, name)
		return
	wanted = _wanted_chunks(app, frappe.get_doc(doctype, name))
	have = store.names_for_doc(doctype, name)
	# document order, not hash order: what reaches the provider must not depend on the record name
	new = [chunk for key, chunk in wanted.items() if key not in have]
	vectors = _embed(doctype, new)  # network first: no write transaction waits on a provider
	store.delete_names(have - wanted.keys())
	store.insert(new, vectors)
	state.bump(app, doctype, synced=started)  # start of the run, so reconcile misses no later change


def _index_guarded(app: str, doctype: str, name: str) -> str:
	"""Empty string on success, else a short error kind. One failing document never stops a batch."""
	try:
		_index_one(app, doctype, name)
	except ProviderError as exc:
		return exc.kind
	except RagStoreError:
		return "store"
	except Exception:
		_log().exception("index failed doctype=%s", doctype)
		return "internal"
	return ""


def index_document(doctype: str, name: str) -> None:
	app = sources.app_of(doctype)
	if app is None or app not in providers.rag_apps() or not state.can_index():
		return
	kind = _index_guarded(app, doctype, name)
	if kind:
		state.bump(app, doctype, failed=1, error_kind=kind)


def _next_names(doctype: str, after: str, limit: int) -> list[str]:
	t = frappe.qb.DocType(doctype)
	query = frappe.qb.from_(t).select(t.name).orderby(t.name).limit(limit)
	if after:
		query = query.where(t.name > after)
	return [r[0] for r in query.run()]


def _enqueue(method: str, job_id: str, **kwargs: object) -> None:
	frappe.enqueue(
		f"compass_ai.rag.indexer.{method}",
		queue="default",
		timeout=JOB_TIMEOUT_S,
		job_id=job_id,
		deduplicate=True,
		enqueue_after_commit=True,
		**kwargs,
	)


def reindex_app(app: str) -> None:
	dim = state.embedding_dimension()
	if dim is None or not store.vector_available():
		return
	store.ensure_table(dim)
	state.adopt_signature_if_empty()
	for doctype in sources.doctypes_of(app):
		state.set_pending(app, doctype, frappe.db.count(doctype))
		_enqueue("reindex_batch", f"compass_reindex:{app}:{doctype}:", app=app, doctype=doctype, after="")


def reindex_batch(app: str, doctype: str, after: str) -> None:
	if app not in providers.rag_apps() or not state.can_index():  # switching an app off stops indexing
		return
	deadline = time.monotonic() + BATCH_TIME_BUDGET_S
	names = _next_names(doctype, after, INDEX_BATCH_DOCS)
	last, done = after, 0
	for name in names:
		kind = _index_guarded(app, doctype, name)
		state.bump(app, doctype, pending=-1, failed=1 if kind else 0, error_kind=kind)
		frappe.db.commit()  # job: short transactions, no long lock on Index State, loss is one document
		last, done = name, done + 1
		if time.monotonic() > deadline:
			break
	if names and (len(names) == INDEX_BATCH_DOCS or done < len(names)):
		# the cursor is in the id, else `deduplicate` blocks this successor of a running job
		_enqueue(
			"reindex_batch", f"compass_reindex:{app}:{doctype}:{last}", app=app, doctype=doctype, after=last
		)
	state.refresh_rag_state()  # bump is a hot path and does not derive the state itself


def purge_app(app: str) -> None:
	while store.delete_app(app):
		frappe.db.commit()  # job: one batch per transaction
	state.delete_app_rows(app)
	frappe.db.commit()


def _field_targets(doctype: str) -> set[str]:
	"""The DocType itself plus every parent that holds it as a table (child fields are indexed there)."""
	df = frappe.qb.DocType("DocField")
	rows = (
		frappe.qb.from_(df).select(df.parent).where((df.options == doctype) & (df.fieldtype == "Table")).run()
	)
	return {doctype, *(r[0] for r in rows)}


def purge_field(doctype: str, fieldname: str) -> None:
	for target in _field_targets(doctype):
		while store.delete_field(target, fieldname):
			frappe.db.commit()  # job: one batch per transaction


def _enabled_apps(doc: Document | None) -> set[str]:
	return {r.app for r in (doc.get("apps") if doc else None) or [] if r.rag_enabled}


def _block_pairs(doc: Document | None) -> set[tuple[str, str]]:
	return {(r.document_type, r.fieldname) for r in (doc.get("field_blocks") if doc else None) or []}


def on_settings_update(doc: Document, method: str | None = None) -> None:
	before = doc.get_doc_before_save()
	old, new = _enabled_apps(before), _enabled_apps(doc)
	sources.invalidate_indexed_doctypes()
	for app in sorted(new - old):
		_enqueue("reindex_app", f"compass_reindex:{app}", app=app)
	for app in sorted(old - new):
		_enqueue("purge_app", f"compass_purge:{app}", app=app)
	for dt, field in sorted(_block_pairs(doc) - _block_pairs(before)):
		_enqueue("purge_field", f"compass_purge_field:{dt}:{field}", doctype=dt, fieldname=field)


def rebuild() -> None:
	dim = state.embedding_dimension()
	if dim is None or not store.vector_available():
		state.refresh_rag_state()
		return
	store.recreate(dim)
	state.delete_all_rows()
	state.set_index_signature(state.current_signature())
	for app in sorted(providers.rag_apps()):
		reindex_app(app)
	state.refresh_rag_state()


def _reconcile_changed(budget: int) -> None:
	rag_apps = providers.rag_apps()
	for doctype, app in sources.indexed_doctypes().items():
		if budget <= 0:
			return
		last = frappe.db.get_value(_STATE_DT, f"{app}|{doctype}", "last_synced_at")
		if app not in rag_apps or last is None:  # never built: reindex_app owns the first run
			continue
		t = frappe.qb.DocType(doctype)
		rows = (
			frappe.qb.from_(t).select(t.name).where(t.modified > last).orderby(t.modified).limit(budget).run()
		)
		for (name,) in rows:
			kind = _index_guarded(app, doctype, name)
			if kind:
				state.bump(app, doctype, failed=1, error_kind=kind)
			frappe.db.commit()  # job: per document
			budget -= 1


def reconcile() -> None:
	if not state.can_index():
		return
	_reconcile_changed(RECONCILE_MAX_DOCS)
	while store.delete_apps_not_in(providers.rag_apps()):
		frappe.db.commit()  # job: one batch per transaction
	housekeeping.reconcile_orphans()
