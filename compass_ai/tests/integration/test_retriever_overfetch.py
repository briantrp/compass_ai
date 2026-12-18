from __future__ import annotations

from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.rag import retriever
from compass_ai.tests.rag_helpers import USER_A, make_doc, make_users, patched, scored


class TestRetrieverOverfetch(IntegrationTestCase):
	def setUp(self) -> None:
		make_users()

	def test_fills_k_from_later_candidates(self):
		good = [make_doc(f"G{i}") for i in range(4)]
		# unreadable: a name that does not exist counts as denied
		rows = []
		for i, g in enumerate(good):
			rows += [scored(f"bad{i}", f"missing-{i}"), scored(f"ok{i}", g)]
		with patched(rows):
			result = retriever.retrieve("q", USER_A, k=3)
		self.assertEqual([h.chunk.name for h in result.hits], ["ok0", "ok1", "ok2"])

	def test_fewer_than_k_readable_returns_fewer(self):
		rows = [scored("bad", "missing-x"), scored("ok", make_doc("G"))]
		with patched(rows):
			self.assertEqual(len(retriever.retrieve("q", USER_A, k=5).hits), 1)

	def test_states_without_exception(self):
		with patched([], rag="off_no_vector") as (search, _e, fake):
			r = retriever.retrieve("q", USER_A)
			self.assertEqual((r.hits, r.state), ((), "off_no_vector"))
			search.assert_not_called()
		with patched([]):
			self.assertEqual(retriever.retrieve("   ", USER_A).state, "empty")
		with patched([], embed_fail=True):
			self.assertEqual(retriever.retrieve("q", USER_A).state, "error")
		from compass_ai.exceptions import RagStoreError

		def boom(*a, **k):
			raise RagStoreError

		with patched(boom):
			self.assertEqual(retriever.retrieve("q", USER_A).state, "error")

	def test_no_leak_in_logs_or_state(self):
		secret_title = "Zebra-Geheimtitel"
		name = make_doc(secret_title)
		frappe.get_doc("User", USER_A).remove_roles(*frappe.get_roles(USER_A))
		frappe.clear_cache(user=USER_A)
		with patched([scored("c1", name)]):
			with mock.patch.object(retriever.frappe, "logger") as logger:
				result = retriever.retrieve("q", USER_A)
		self.assertEqual(result.state, "ok")
		text = " ".join(str(c) for c in logger.return_value.info.call_args_list)
		self.assertNotIn(secret_title, text)
		self.assertIn("kept=%s", text)
		self.assertEqual(logger.return_value.info.call_args.args[2], 0)
		self.assertNotIn("removed", text)
