"""Shared setup of the cross-channel permission suite (P30): two users, a probe DocType, six cases.

Test code only. The probe DocType is `custom = 1`, created in `setUpClass` and dropped in `tearDownClass`.
Rights are never guessed: where Frappe decides (a share against a user permission) the oracle is
`frappe.has_permission`, asked for the user under test and never for Administrator.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, create_autospec, patch

import frappe

from compass_ai import field_access
from compass_ai.constants import ROLE_ADMIN, ROLE_AGENT_BUILDER, ROLE_USER
from compass_ai.install import ensure_roles, ensure_settings
from compass_ai.rag import indexer, sources, store
from compass_ai.tests.factories import _ensure_doctype, _ensure_role
from compass_ai.tests.helpers import as_user, make_user
from compass_ai.tests.llm_mock import FakeLLM
from compass_ai.tools.context import new_tool_context
from compass_ai.types import ToolContext

__all__ = ["as_user"]  # re-exported: the suite takes `as_user` from here

PROBE = "Perm Probe Doc"  # no prefix "Compass ": the tools and the default RAG source skip that prefix
READER, AUDITOR = "Perm Probe Reader", "Perm Probe Auditor"
CASES = ("baseline", "no_role", "user_permission", "permlevel", "share", "revocation")
EMBED_DIM = 4
RAG_APP = "perm_probe_app"
SECRET_VALUES = ("pw-ch-sentinel", "pw-de-sentinel")  # noqa: S105 (invented test values)
RESTRICTED_VALUES = ("note-ch", "note-de")
PASSWORD = "api_secret"  # noqa: S105 (field name)
DOMAIN = "example.test"


@dataclass(frozen=True, slots=True)
class Actors:
	a: str
	b: str
	c: str
	d: str
	admin_only: str
	builder: str
	sysmgr: str


@dataclass(frozen=True, slots=True)
class ProbeDocs:
	ch: str  # region Switzerland
	de: str  # region Germany


@dataclass(frozen=True, slots=True)
class CaseSetup:
	case: str
	user: str
	name: str
	readable: bool | None  # None: ask the oracle (Frappe decides a share against a user permission)
	sees_restricted: bool
	revoke: Callable[[], None] | None = None


def _email(local: str) -> str:
	return f"perm-{local}@{DOMAIN}"


def _roles_of(actors: Actors) -> dict[str, tuple[str, ...]]:
	return {
		actors.a: (ROLE_USER, READER, AUDITOR),
		actors.b: (ROLE_USER, READER),
		actors.c: (ROLE_USER,),
		actors.d: (READER,),
		actors.admin_only: (ROLE_ADMIN,),
		actors.builder: (ROLE_AGENT_BUILDER,),
		actors.sysmgr: ("System Manager",),
	}


def make_actors() -> Actors:
	"""Idempotent: roles, users and the user permission of B (region Germany)."""
	ensure_roles()
	ensure_settings()
	for role in (READER, AUDITOR):
		_ensure_role(role)
	actors = Actors(*(_email(n) for n in ("a", "b", "c", "d", "admin", "builder", "sysmgr")))
	for user, roles in _roles_of(actors).items():
		make_user(user, roles)
	if not frappe.db.exists(
		"User Permission", {"user": actors.b, "allow": "Country", "for_value": "Germany"}
	):
		frappe.get_doc(
			{"doctype": "User Permission", "user": actors.b, "allow": "Country", "for_value": "Germany"}
		).insert(ignore_permissions=True)
	frappe.db.commit()
	return actors


def make_probe_doctype() -> None:
	"""Idempotent. Level 1 needs a level 0 row for its role (Frappe refuses it otherwise)."""
	_ensure_doctype(
		PROBE,
		[
			{"fieldname": "title", "fieldtype": "Data", "label": "Title", "reqd": 1, "in_list_view": 1},
			{"fieldname": "body", "fieldtype": "Long Text", "label": "Body"},
			{"fieldname": "region", "fieldtype": "Link", "label": "Region", "options": "Country"},
			{"fieldname": "restricted_note", "fieldtype": "Data", "label": "Restricted note", "permlevel": 1},
			{"fieldname": PASSWORD, "fieldtype": "Password", "label": "Api secret"},
		],
		title_field="title",
		permissions=[
			{"role": READER, "read": 1, "write": 1, "create": 1, "share": 1, "permlevel": 0},
			{"role": AUDITOR, "read": 1, "permlevel": 0},
			{"role": AUDITOR, "read": 1, "permlevel": 1},
		],
	)
	frappe.db.commit()


def drop_probe() -> None:
	"""tearDownClass: probe rows, shares, users, then the DocType itself."""
	frappe.db.rollback()
	if frappe.db.exists("DocType", PROBE):
		frappe.db.delete(PROBE)
		frappe.delete_doc("DocType", PROBE, force=True, ignore_permissions=True)
	frappe.db.delete("DocShare", {"share_doctype": PROBE})
	frappe.db.delete("Comment", {"reference_doctype": PROBE})
	frappe.db.delete("User Permission", {"allow": "Country", "user": ("like", f"perm-%@{DOMAIN}")})
	for local in ("a", "b", "c", "d", "admin", "builder", "sysmgr", "rev"):
		if frappe.db.exists("User", _email(local)):
			frappe.delete_doc("User", _email(local), force=True, ignore_permissions=True)
	frappe.db.commit()


def make_probe_docs() -> ProbeDocs:
	frappe.db.delete(PROBE)
	names = []
	for tag, country, region in (("ch", "alpha", "Switzerland"), ("de", "beta", "Germany")):
		doc = frappe.get_doc(
			{
				"doctype": PROBE,
				"title": f"{country.title()} title {tag}",
				"body": f"{country}-{tag}",
				"region": region,
				"restricted_note": f"note-{tag}",
				PASSWORD: f"pw-{tag}-sentinel",
			}
		)
		doc.insert(ignore_permissions=True)
		names.append(doc.name)
	frappe.db.commit()
	return ProbeDocs(*names)


def oracle_readable(user: str, name: str) -> bool:
	assert user != "Administrator"  # the oracle is never built from Administrator
	return bool(frappe.has_permission(PROBE, "read", doc=name, user=user))


def expected_readable(setup: CaseSetup) -> bool:
	return setup.readable if setup.readable is not None else oracle_readable(setup.user, setup.name)


def _reset(actors: Actors) -> None:
	frappe.db.rollback()
	frappe.db.delete("DocShare", {"share_doctype": PROBE})
	for user, roles in _roles_of(actors).items():
		make_user(user, roles)
	frappe.db.commit()
	for user in _roles_of(actors):
		frappe.clear_cache(user=user)


def _revoke_reader(user: str) -> None:
	frappe.get_doc("User", user).remove_roles(READER)
	frappe.db.commit()
	frappe.clear_cache(user=user)


def prepare_case(case: str, actors: Actors, docs: ProbeDocs) -> CaseSetup:
	_reset(actors)
	if case == "baseline":
		return CaseSetup(case, actors.a, docs.ch, True, True)
	if case == "no_role":
		return CaseSetup(case, actors.c, docs.ch, False, False)
	if case == "user_permission":
		return CaseSetup(case, actors.b, docs.ch, False, False)
	if case == "permlevel":
		return CaseSetup(case, actors.b, docs.de, True, False)
	if case == "share":
		frappe.share.add(PROBE, docs.ch, actors.b, read=1)
		frappe.db.commit()
		frappe.clear_cache(user=actors.b)
		return CaseSetup(case, actors.b, docs.ch, None, False)
	if case == "revocation":
		return CaseSetup(case, actors.b, docs.de, True, False, lambda: _revoke_reader(actors.b))
	raise ValueError(case)


def _scalar(row: Any) -> Any:
	return {k: v for k, v in row.as_dict().items() if k not in _ROW_META}


_ROW_META = frozenset(
	{"name", "idx", "creation", "modified", "owner", "modified_by", "parent", "parentfield", "parenttype"}
	| {"doctype", "docstatus"}
)


@contextmanager
def settings_override(**values: Any) -> Iterator[None]:
	"""Set fields of Compass Settings (table fields as lists of dicts) and put them back afterwards."""

	def write(data: dict[str, Any]) -> None:
		with patch("frappe.enqueue"):  # saving settings queues index jobs, none may run in a test
			doc = frappe.get_doc("Compass Settings")
			for key, value in data.items():
				doc.set(key, value)
			doc.save(ignore_permissions=True)
			frappe.db.commit()

	doc = frappe.get_doc("Compass Settings")
	before = {
		k: [_scalar(r) for r in doc.get(k)] if isinstance(doc.get(k), list) else doc.get(k) for k in values
	}
	write(values)
	try:
		yield
	finally:
		write(before)


def tool_ctx(user: str) -> ToolContext:
	return new_tool_context(user, "c", "m", field_access.blocks(user))


def fake_embedding_client() -> MagicMock:
	client = create_autospec(FakeLLM, instance=True)
	client.embed.side_effect = lambda texts: [[1.0, 0.0, 0.0, 0.0] for _ in texts]
	return client


def fake_chat_client(*events) -> FakeLLM:
	return FakeLLM([list(events)])


@contextmanager
def rag_environment(*, app_on: bool = True) -> Iterator[MagicMock]:
	"""Index and retriever see one fake app over the probe DocType and a fixed embedder."""
	client = fake_embedding_client()
	apps = frozenset({RAG_APP}) if app_on else frozenset()
	with ExitStack() as stack:
		enter = stack.enter_context
		enter(patch.object(sources, "indexed_doctypes", return_value={PROBE: RAG_APP}))
		enter(patch.object(sources, "attachments_enabled", return_value=False))
		enter(patch("compass_ai.providers.rag_apps", return_value=apps))
		enter(patch("compass_ai.rag.state.can_index", return_value=True))
		enter(patch("compass_ai.providers.client", return_value=SimpleNamespace(name="prov")))
		enter(patch("compass_ai.rag.indexer.connect", return_value=client))
		enter(patch("compass_ai.rag.retriever.connect", return_value=client))
		enter(patch("compass_ai.usage.record"))
		yield client


def seed_chunks(docs: ProbeDocs) -> None:
	"""Index both probe documents with the fixed embedder. Needs the table (`store.recreate`) and `rag_environment`."""
	for name in (docs.ch, docs.de):
		indexer.index_document(PROBE, name)
	frappe.db.commit()


def make_chunk_table() -> None:
	store.recreate(EMBED_DIM)
