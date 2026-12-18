from __future__ import annotations

from frappe.tests import IntegrationTestCase

from compass_ai.rag import retriever
from compass_ai.tests.factories import PARENT
from compass_ai.tests.rag_helpers import USER_A, make_doc, make_users, patched, scored


class TestRetrieverFields(IntegrationTestCase):
	def setUp(self) -> None:
		make_users()
		self.name = make_doc("Alpha")

	def _hits(self, field: str, **kw):
		with patched([scored("c1", self.name, field=field)], **kw):
			return retriever.retrieve("alpha", USER_A).hits

	def test_plain_field_passes(self):
		self.assertEqual(len(self._hits("title")), 1)

	def test_field_raised_to_permlevel_after_indexing(self):
		# secret_note sits at permlevel 1 in the test DocType: a stale chunk must not surface
		self.assertEqual(self._hits("secret_note"), ())

	def test_block_list_set_after_indexing(self):
		self.assertEqual(self._hits("title", blocks=frozenset({(PARENT, "title")})), ())

	def test_password_field_chunk_is_dropped(self):
		self.assertEqual(self._hits("api_secret"), ())

	def test_unknown_field_and_child_table(self):
		self.assertEqual(self._hits("gone_field"), ())
		# child field at permlevel 0 is fine
		self.assertEqual(len(self._hits("items.1.description")), 1)
