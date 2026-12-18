"""Shared setup for the retriever tests: documents, users, a fake embedder and a scripted store."""

from __future__ import annotations

from contextlib import ExitStack, contextmanager
from unittest import mock

import frappe

from compass_ai.constants import RAG_ROUNDS  # noqa: F401  (re-exported for the budget test)
from compass_ai.rag import retriever, store
from compass_ai.rag.store import ScoredChunk
from compass_ai.tests import helpers
from compass_ai.tests.factories import PARENT, ROLE_BASE, ROLE_PRIV, make_test_doctypes
from compass_ai.tests.helpers import as_user
from compass_ai.tests.llm_mock import FakeLLM
from compass_ai.types import AIState, Chunk

APP = "compass_test_app"
USER_A = "retr_a@example.com"
USER_B = "retr_b@example.com"

__all__ = ["APP", "USER_A", "USER_B", "as_user", "make_doc", "scored", "make_user", "make_users", "patched"]


def make_user(email: str, roles: tuple[str, ...] = ()) -> str:
	return helpers.make_user(email, roles)


def make_users() -> None:
	make_test_doctypes()
	make_user(USER_A, (ROLE_BASE,))
	make_user(USER_B, (ROLE_PRIV,))


def make_doc(title: str) -> str:
	doc = frappe.get_doc({"doctype": PARENT, "title": title}).insert(ignore_permissions=True)
	return doc.name


def scored(name: str, docname: str, field: str = "title", score: float = 0.9, app: str = APP) -> ScoredChunk:
	return ScoredChunk(Chunk(name, app, PARENT, docname, field, "h" * 64, f"text {name}"), score)


@contextmanager
def patched(rows, *, rag: str = "on", apps=(APP,), blocks=frozenset(), embed_fail=False):
	"""Retriever with a fake embedder and `store.search` returning `rows` (list or callable)."""
	fake = FakeLLM(embeddings=[[1.0, 0.0]])
	if embed_fail:
		from compass_ai.exceptions import ProviderError

		fake.embed = mock.Mock(side_effect=ProviderError("x", kind="network"))
	search = mock.create_autospec(store.search, side_effect=rows if callable(rows) else None)
	if not callable(rows):
		search.return_value = list(rows)
	with ExitStack() as stack:
		stack.enter_context(
			mock.patch.object(retriever.providers, "ai_state", return_value=AIState("active", rag))
		)
		stack.enter_context(mock.patch.object(retriever.providers, "rag_apps", return_value=frozenset(apps)))
		stack.enter_context(mock.patch.object(retriever.providers, "client"))
		stack.enter_context(mock.patch.object(retriever, "connect", return_value=fake))
		stack.enter_context(mock.patch.object(retriever.field_access, "blocks", return_value=blocks))
		stack.enter_context(mock.patch.object(retriever.store, "search", search))
		enq = stack.enter_context(mock.patch.object(retriever.frappe, "enqueue"))
		yield search, enq, fake
