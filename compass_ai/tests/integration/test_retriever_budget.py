from __future__ import annotations

from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.constants import CANDIDATE_FACTOR, RAG_ROUNDS
from compass_ai.rag import retriever
from compass_ai.tests.rag_helpers import USER_A, make_doc, make_users, patched, scored


class TestRetrieverBudget(IntegrationTestCase):
	def setUp(self) -> None:
		make_users()

	def test_at_most_rounds_with_growing_limit_and_one_check_per_doc(self):
		name = make_doc("Only")
		calls: list[int] = []

		def search(qvec, *, apps, doctype, limit):
			calls.append(limit)
			return [scored(f"c{i}", f"missing-{i}") for i in range(limit)] + [scored("z", name)][:0]

		real = frappe.permissions.has_permission
		with patched(search), mock.patch.object(frappe.permissions, "has_permission", wraps=real) as perm:
			retriever.retrieve("q", USER_A, k=2)
		self.assertEqual(len(calls), RAG_ROUNDS)
		n = CANDIDATE_FACTOR * 2
		self.assertEqual(calls, [n * (i + 1) for i in range(RAG_ROUNDS)])
		docs = [c.args[0:1] + (c.kwargs["doc"],) for c in perm.call_args_list]
		self.assertEqual(len(docs), len(set(docs)))

	def test_same_document_checked_once(self):
		name = make_doc("Doc")
		rows = [scored(f"c{i}", name) for i in range(5)]
		with (
			patched(rows),
			mock.patch.object(frappe.permissions, "has_permission", return_value=True) as perm,
		):
			retriever.retrieve("q", USER_A, k=5)
		self.assertEqual(perm.call_count, 1)
