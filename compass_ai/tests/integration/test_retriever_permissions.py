from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.rag import retriever
from compass_ai.tests.factories import PARENT, ROLE_BASE
from compass_ai.tests.rag_helpers import USER_A, USER_B, make_doc, make_users, patched, scored


class TestRetrieverPermissions(IntegrationTestCase):
	def setUp(self) -> None:
		make_users()
		self.name = make_doc("Alpha")
		self.rows = [scored("c1", self.name)]

	def _hits(self, user: str):
		with patched(self.rows):
			return retriever.retrieve("alpha", user).hits

	def test_role_decides_per_user(self):
		# USER_A has the base role only; make the DocType readable for A but not for B
		self.assertEqual(len(self._hits(USER_A)), 1)
		frappe.get_doc("User", USER_B).remove_roles(*frappe.get_roles(USER_B))
		frappe.clear_cache(user=USER_B)
		self.assertEqual(self._hits(USER_B), ())

	def test_result_carries_no_count_of_removed(self):
		frappe.get_doc("User", USER_B).remove_roles(*frappe.get_roles(USER_B))
		frappe.clear_cache(user=USER_B)
		with patched(self.rows):
			result = retriever.retrieve("alpha", USER_B)
		self.assertEqual((result.hits, result.state), ((), "ok"))
		self.assertEqual(set(result.__slots__), {"hits", "state"})

	def test_user_permission_on_owner_field(self):
		frappe.permissions.add_user_permission(PARENT, self.name, USER_A)
		other = make_doc("Beta")
		self.rows = [scored("c1", self.name), scored("c2", other)]
		names = {h.source.docname for h in self._hits(USER_A)}
		self.assertEqual(names, {self.name})
		frappe.permissions.remove_user_permission(PARENT, self.name, USER_A)

	def test_share_grants_and_revoke_removes(self):
		frappe.get_doc("User", USER_B).remove_roles(*frappe.get_roles(USER_B))
		frappe.clear_cache(user=USER_B)
		frappe.share.add(PARENT, self.name, USER_B, read=1)
		self.assertEqual(len(self._hits(USER_B)), 1)
		frappe.share.remove(PARENT, self.name, USER_B)
		self.assertEqual(self._hits(USER_B), ())
		self.assertIn(ROLE_BASE, frappe.get_roles(USER_A))
