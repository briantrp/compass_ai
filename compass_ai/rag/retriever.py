"""Question-time retrieval. Every hit is re-checked for the asking user before it can reach a model.

Nothing here writes (the tool runs under `frappe.db.read_only()`), nothing is cached across calls and
nothing reports how many candidates were dropped: that count would be an oracle for hidden documents.
"""

from __future__ import annotations

import time
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

import frappe

from compass_ai import field_access, providers, restrictions
from compass_ai.constants import CANDIDATE_FACTOR, CANDIDATE_MAX, RAG_K_DEFAULT, RAG_K_MAX, RAG_ROUNDS
from compass_ai.exceptions import AIOff, ProviderError, RagStoreError
from compass_ai.llm.client import connect
from compass_ai.rag import store
from compass_ai.rag.store import ScoredChunk
from compass_ai.types import Chunk, Hit, RetrievalResult, SourceRef

QUERY_MAX_CHARS = 2000
CLEANUP_MAX = 20


@dataclass(slots=True)
class _Memo:
	allowed: dict[tuple[str, str], bool] = field(default_factory=dict)
	gone: set[tuple[str, str]] = field(default_factory=set)


def _embed_query(text: str) -> list[float] | None:
	try:
		client = connect(providers.client("embedding"))
	except (AIOff, ProviderError):
		return None
	try:
		vectors = client.embed([text])
	except ProviderError as exc:
		frappe.logger("compass_ai").warning("retrieve embed failed kind=%s", exc.kind)
		return None
	finally:
		client.close()
	return list(vectors[0]) if len(vectors) == 1 else None


def retrieve(query: str, user: str, k: int = RAG_K_DEFAULT, doctype: str | None = None) -> RetrievalResult:
	"""Never raises for provider or store trouble: the state says why there is nothing."""
	started = time.monotonic()
	k = max(1, min(int(k), RAG_K_MAX))
	rag = providers.ai_state().rag
	if rag != "on":
		return RetrievalResult((), rag)
	text = (query or "").strip()[:QUERY_MAX_CHARS]
	if not text:
		return RetrievalResult((), "empty")
	qvec = _embed_query(text)
	if qvec is None:
		return RetrievalResult((), "error")
	apps, blocks, memo = providers.rag_apps(), field_access.blocks(), _Memo()
	n = min(CANDIDATE_FACTOR * k, CANDIDATE_MAX)
	kept: list[ScoredChunk] = []
	done: set[str] = set()
	for rnd in range(RAG_ROUNDS):
		limit = min(n * (rnd + 1), CANDIDATE_MAX)  # growing LIMIT, never an offset
		try:
			rows = store.search(qvec, apps=apps, doctype=doctype, limit=limit)
		except RagStoreError:
			return RetrievalResult((), "error")
		fresh = [r for r in rows if r.chunk.name not in done]  # skip what was already judged
		done.update(r.chunk.name for r in fresh)
		kept += [r for r in fresh if _passes(r.chunk, user, apps, blocks, memo)]
		if len(kept) >= k or len(rows) < limit or limit >= CANDIDATE_MAX:
			break
	_cleanup(memo.gone)
	hits = tuple(_to_hit(r, user) for r in kept[:k])
	frappe.logger("compass_ai").info(
		"retrieve k=%s kept=%s ms=%s", k, len(hits), int((time.monotonic() - started) * 1000)
	)
	return RetrievalResult(hits, "ok")


def _passes(
	chunk: Chunk,
	user: str,
	apps: Collection[str],
	blocks: frozenset[tuple[str, str]],
	memo: _Memo,
) -> bool:
	return (
		field_access.chunk_still_allowed(chunk, blocks, apps)
		and _may_read(chunk.doctype, chunk.docname, user, memo)
		and not restrictions.chunk_withheld(user, chunk.doctype, chunk.field)
	)


def _may_read(doctype: str, docname: str, user: str, memo: _Memo) -> bool:
	key = (doctype, docname)
	if key not in memo.allowed:
		try:
			memo.allowed[key] = bool(
				frappe.permissions.has_permission(doctype, "read", doc=docname, user=user, print_logs=False)
			)
		except frappe.DoesNotExistError:  # deleted or DocType removed: same as denied
			memo.allowed[key] = False
			memo.gone.add(key)
	return memo.allowed[key]


def _label(doctype: str, docname: str, user: str) -> str:
	"""Title only if the user may read the title field itself; callers checked the document first."""
	title_field = frappe.get_meta(doctype).title_field
	if title_field and title_field in {f.fieldname for f in field_access.readable_fields(doctype, user)}:
		return str(frappe.db.get_value(doctype, docname, title_field) or docname)
	return docname


def _to_hit(scored: ScoredChunk, user: str) -> Hit:
	c = scored.chunk
	return Hit(c, scored.score, SourceRef(c.doctype, c.docname, _label(c.doctype, c.docname, user)))


def _cleanup(gone: set[tuple[str, str]]) -> None:
	"""Queue the removal of chunks of vanished documents. The job deletes, this call must not write."""
	for dt, name in sorted(gone)[:CLEANUP_MAX]:
		frappe.enqueue(
			"compass_ai.rag.indexer.index_document",
			queue="short",
			job_id=f"compass_idx:{dt}:{name}",
			deduplicate=True,
			doctype=dt,
			name=name,
		)


def revalidate_sources(user: str, sources: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
	"""Re-check stored sources at reload time. Without access only `accessible: False` comes back."""
	memo, out = _Memo(), []
	for src in sources:
		doctype = str(src.get("doctype") or "")
		docname = str(src.get("docname") or src.get("name") or "")
		if not (doctype and docname and _may_read(doctype, docname, user, memo)):
			out.append({"accessible": False})
			continue
		out.append({**src, "accessible": True, "label": _label(doctype, docname, user)})
	return out
