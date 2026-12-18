from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.rag import retriever
from compass_ai.tests.rag_helpers import APP, USER_A, make_doc, make_users, patched, scored


class TestRetrieverRevocation(IntegrationTestCase):
	def setUp(self) -> None:
		make_users()
		self.name = make_doc("Alpha")
		self.rows = [scored("c1", self.name)]

	def test_role_revoked_between_two_questions(self):
		with patched(self.rows):
			self.assertEqual(len(retriever.retrieve("q", USER_A).hits), 1)
			frappe.get_doc("User", USER_A).remove_roles(*frappe.get_roles(USER_A))
			frappe.clear_cache(user=USER_A)
			self.assertEqual(retriever.retrieve("q", USER_A).hits, ())

	def test_app_switched_off_filters_without_cleanup_job(self):
		with patched(self.rows, apps=("other_app",)) as (_s, enqueue, _f):
			self.assertEqual(retriever.retrieve("q", USER_A).hits, ())
			enqueue.assert_not_called()
		self.assertEqual(APP, "compass_test_app")

	def test_deleted_document_queues_cleanup_and_writes_nothing(self):
		frappe.delete_doc(self.rows[0].chunk.doctype, self.name, force=True)
		before = frappe.db.sql("select count(*) from `tabVersion`")[0][0]
		with patched(self.rows) as (_s, enqueue, _f):
			self.assertEqual(retriever.retrieve("q", USER_A).hits, ())
		kwargs = enqueue.call_args.kwargs
		self.assertEqual(kwargs["job_id"], f"compass_idx:{self.rows[0].chunk.doctype}:{self.name}")
		self.assertEqual(frappe.db.sql("select count(*) from `tabVersion`")[0][0], before)

	def test_revalidate_sources(self):
		src = {"doctype": self.rows[0].chunk.doctype, "docname": self.name, "label": "old"}
		gone = {"doctype": src["doctype"], "docname": "nope-123"}
		out = retriever.revalidate_sources(USER_A, [src, gone])
		self.assertTrue(out[0]["accessible"])
		self.assertEqual(out[1], {"accessible": False})
		frappe.get_doc("User", USER_A).remove_roles(*frappe.get_roles(USER_A))
		frappe.clear_cache(user=USER_A)
		self.assertEqual(retriever.revalidate_sources(USER_A, [src]), [{"accessible": False}])
