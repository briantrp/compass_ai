"""The only module with SQL on `compass_chunk` (the raw vector table, not a DocType).

No permission system lives here: only the RAG services call these functions, and none of them is
reachable from a whitelisted method. Callers commit; DDL ends the transaction on its own.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime

import frappe
import MySQLdb

from compass_ai.constants import CACHE_VECTOR_OK, CACHE_VECTOR_OK_TTL_S
from compass_ai.exceptions import RagStoreError
from compass_ai.types import Chunk

TABLE = "compass_chunk"
VECTOR_OK_KEY = CACHE_VECTOR_OK  # "compass:vector_ok", 3600 s
VECTOR_OK_TTL_S = CACHE_VECTOR_OK_TTL_S
MAX_DIMENSION = 16000
PURGE_BATCH = 5000

# Spike S5 (a): a VECTOR INDEX needs a NOT NULL column (MariaDB 11.8, error 1252 otherwise).
_CREATE = (
	"CREATE TABLE IF NOT EXISTS compass_chunk ("
	"name CHAR(40) NOT NULL PRIMARY KEY, app VARCHAR(140) NOT NULL, doctype VARCHAR(140) NOT NULL, "
	"docname VARCHAR(255) NOT NULL, field VARCHAR(255) NOT NULL, content_hash CHAR(64) NOT NULL, "
	"content MEDIUMTEXT NOT NULL, embedding VECTOR({dim}) NOT NULL, modified DATETIME(6) NOT NULL, "
	"KEY idx_doc (doctype, docname), KEY idx_app (app), VECTOR INDEX (embedding) DISTANCE=cosine"
	") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
)

_SEARCH = (
	"SELECT name, app, doctype, docname, field, content_hash, content, "
	"VEC_DISTANCE_COSINE(embedding, VEC_FromText(%(q)s)) AS dist FROM compass_chunk "
	"WHERE app IN %(apps)s {extra} ORDER BY dist LIMIT %(n)s"
)


@dataclass(frozen=True, slots=True)
class ScoredChunk:
	chunk: Chunk
	score: float  # 1 - cosine distance, clamped to 0..1


def _dimension(value: int) -> int:
	if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_DIMENSION:
		raise ValueError("dimension must be an int between 1 and MAX_DIMENSION")
	return value  # DDL has no parameters: only a checked int goes into the text


def vector_literal(vector: Sequence[float]) -> str:
	if not vector or not all(math.isfinite(x) for x in vector):
		raise ValueError("vector must be non-empty and finite")
	return "[" + ",".join(repr(float(x)) for x in vector) + "]"


def _store_error(exc: Exception) -> RagStoreError:
	# the MySQL text can echo data: log only, never into the user-facing message
	frappe.logger("compass_ai").error("rag store failed: %s", type(exc).__name__)
	return RagStoreError()


def _score(dist: float | None) -> float:
	return min(1.0, max(0.0, 1.0 - float(dist if dist is not None else 1.0)))


def ensure_table(dimension: int) -> None:
	frappe.db.sql_ddl(_CREATE.format(dim=_dimension(dimension)))


def recreate(dimension: int) -> None:
	dim = _dimension(dimension)  # check first: an error leaves the old table in place
	frappe.db.sql_ddl("DROP TABLE IF EXISTS compass_chunk")
	frappe.db.sql_ddl(_CREATE.format(dim=dim))


def vector_available(*, force: bool = False) -> bool:
	if not force:
		cached = frappe.cache.get_value(VECTOR_OK_KEY)
		if cached is not None:
			return bool(cached)
	try:
		frappe.db.sql("SELECT VEC_DISTANCE_COSINE(VEC_FromText('[1,0]'), VEC_FromText('[0,1]'))")
		ok = True
	except MySQLdb.MySQLError:  # frappe uses mysqlclient: old MariaDB or MySQL lacks the VEC_* functions
		ok = False
	frappe.cache.set_value(VECTOR_OK_KEY, 1 if ok else 0, expires_in_sec=VECTOR_OK_TTL_S)
	return ok


def insert(chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]) -> None:
	if len(chunks) != len(vectors):
		raise ValueError("chunks and vectors must have the same length")
	if not chunks:
		return
	values: dict[str, object] = {"now": datetime.now()}
	rows = []
	for i, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
		values.update(
			{
				f"n{i}": chunk.name,
				f"a{i}": chunk.app,
				f"d{i}": chunk.doctype,
				f"m{i}": chunk.docname,
				f"f{i}": chunk.field,
				f"h{i}": chunk.content_hash,
				f"c{i}": chunk.content,
				f"v{i}": vector_literal(vector),
			}
		)
		rows.append(
			f"(%(n{i})s, %(a{i})s, %(d{i})s, %(m{i})s, %(f{i})s, %(h{i})s, %(c{i})s, "
			f"VEC_FromText(%(v{i})s), %(now)s)"
		)
	# only counter based placeholders are joined into the text, every value is bound
	sql = (
		"INSERT INTO compass_chunk (name, app, doctype, docname, field, content_hash, content, "  # noqa: S608
		"embedding, modified) VALUES " + ", ".join(rows) + " ON DUPLICATE KEY UPDATE "
		"content = VALUES(content), embedding = VALUES(embedding), modified = VALUES(modified)"
	)
	_run(sql, values)


def _run(sql: str, values: dict) -> None:
	try:
		frappe.db.sql(sql, values)
	except MySQLdb.MySQLError as exc:
		raise _store_error(exc) from exc


def _deleted(sql: str, values: dict) -> int:
	try:
		frappe.db.sql(sql, values)
		return int(frappe.db.sql("SELECT ROW_COUNT()")[0][0])
	except MySQLdb.MySQLError as exc:
		raise _store_error(exc) from exc


def search(
	qvec: Sequence[float], *, apps: Collection[str], doctype: str | None, limit: int
) -> list[ScoredChunk]:
	if not apps:
		return []
	extra = "AND doctype = %(dt)s" if doctype else ""
	values = {"q": vector_literal(qvec), "apps": tuple(apps), "dt": doctype, "n": int(limit)}
	try:
		rows = frappe.db.sql(_SEARCH.format(extra=extra), values, as_dict=True)  # noqa: S608
	except MySQLdb.MySQLError as exc:
		raise _store_error(exc) from exc
	return [
		ScoredChunk(
			Chunk(
				name=r["name"],
				app=r["app"],
				doctype=r["doctype"],
				docname=r["docname"],
				field=r["field"],
				content_hash=r["content_hash"],
				content=r["content"],
			),
			_score(r["dist"]),
		)
		for r in rows
	]


def names_for_doc(doctype: str, docname: str) -> set[str]:
	try:
		rows = frappe.db.sql(
			"SELECT name FROM compass_chunk WHERE doctype = %(dt)s AND docname = %(dn)s",
			{"dt": doctype, "dn": docname},
		)
	except MySQLdb.MySQLError as exc:
		raise _store_error(exc) from exc
	return {r[0] for r in rows}


def delete_names(names: Collection[str]) -> None:
	if names:
		_run("DELETE FROM compass_chunk WHERE name IN %(names)s", {"names": tuple(names)})


def delete_doc(doctype: str, docname: str) -> None:
	_run(
		"DELETE FROM compass_chunk WHERE doctype = %(dt)s AND docname = %(dn)s",
		{"dt": doctype, "dn": docname},
	)


def delete_app(app: str, batch: int = PURGE_BATCH) -> int:
	return _deleted(
		"DELETE FROM compass_chunk WHERE app = %(app)s LIMIT %(n)s", {"app": app, "n": int(batch)}
	)


def delete_apps_not_in(apps: Collection[str], batch: int = PURGE_BATCH) -> int:
	if not apps:
		return _deleted("DELETE FROM compass_chunk LIMIT %(n)s", {"n": int(batch)})
	return _deleted(
		"DELETE FROM compass_chunk WHERE app NOT IN %(apps)s LIMIT %(n)s",
		{"apps": tuple(apps), "n": int(batch)},
	)


def delete_field(doctype: str, fieldname: str, batch: int = PURGE_BATCH) -> int:
	# `_` and `%` in a field name are LIKE wildcards: escape them, else item_name also hits itemXname
	escaped = fieldname.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
	return _deleted(
		"DELETE FROM compass_chunk WHERE doctype = %(dt)s AND "
		"(field = %(f)s OR field LIKE %(suffix)s ESCAPE '\\\\') LIMIT %(n)s",
		{"dt": doctype, "f": fieldname, "suffix": "%." + escaped, "n": int(batch)},
	)


def list_docs(after: tuple[str, str] | None, limit: int) -> list[tuple[str, str]]:
	values: dict[str, object] = {"n": int(limit)}
	where = ""
	if after is not None:
		where = "WHERE (doctype, docname) > (%(d)s, %(m)s)"
		values.update({"d": after[0], "m": after[1]})
	try:
		rows = frappe.db.sql(
			f"SELECT DISTINCT doctype, docname FROM compass_chunk {where} "  # noqa: S608
			"ORDER BY doctype, docname LIMIT %(n)s",
			values,
		)
	except MySQLdb.MySQLError as exc:
		raise _store_error(exc) from exc
	return [(r[0], r[1]) for r in rows]
