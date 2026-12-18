from __future__ import annotations

from unittest.mock import patch

import frappe

from compass_ai.tests.helpers import as_user
from compass_ai.tests.more_tools_case import ORDER, MoreToolsCase, run
from compass_ai.tests.tool_fixtures import ITEM, PARTY, PARTY_ONE, PARTY_TWO, USER_A, USER_B, USER_C


class TestLinkedDocuments(MoreToolsCase):
	def linked(self, user: str, name: str = PARTY_ONE, **args):
		return run(user, "get_linked_documents", {"doctype": PARTY, "name": name, **args})

	def test_orders_of_a_party_for_both_users(self):
		a = self.linked(USER_A)
		self.assertTrue(a.ok, a)
		orders = {r["name"] for r in a.data["linked"] if r["doctype"] == ORDER}
		self.assertEqual(orders, {self.o1, self.o2, self.o3})
		first = next(r for r in a.data["linked"] if r["name"] == self.o1)
		self.assertEqual((first["title"], first["status"]), ("Order one", "Open"))

	def test_user_permission_hides_the_other_party_entirely(self):
		denied = self.linked(USER_B, PARTY_TWO)
		self.assertEqual((denied.ok, denied.error_code), (False, "not_found_or_denied"))
		self.assertEqual(self.linked(USER_C).error_code, "not_found_or_denied")
		unknown = self.linked(USER_B, "Toolfix Nope")
		self.assertEqual(unknown.error_code, denied.error_code)

	def test_only_readable_documents_are_listed(self):
		# the item of party one is readable for B, orders of party two are never part of party one
		self.assertTrue(self.linked(USER_B).ok)
		with as_user(USER_B):
			self.assertFalse(frappe.has_permission(ORDER, "read", doc=self.o4))
		names = {r["name"] for r in self.linked(USER_B).data["linked"]}
		self.assertNotIn(self.o4, names)

	def test_filter_to_one_doctype_and_limit(self):
		only = self.linked(USER_A, linked_doctype=ITEM)
		self.assertEqual(
			{r["doctype"] for r in only.data["linked"]}, {ITEM} & {r["doctype"] for r in only.data["linked"]}
		)
		limited = self.linked(USER_A, limit=1)
		self.assertEqual(len(limited.data["linked"]), 1)
		self.assertTrue(limited.data["has_more"])

	def test_closed_app_hides_the_linked_doctype(self):
		with patch("compass_ai.tools.linked.app_records_allowed", return_value=False):
			self.assertEqual(self.linked(USER_A).data["linked"], [])


class TestGetActivity(MoreToolsCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		doc = frappe.get_doc(ORDER, cls.o1)
		doc.title, doc.margin, doc.status = "Order one renamed", 99, "Closed"
		doc.flags.ignore_permissions = True
		doc.save(ignore_version=False)  # tests skip Version rows by default
		frappe.get_doc(
			{
				"doctype": "Comment",
				"comment_type": "Comment",
				"reference_doctype": ORDER,
				"reference_name": cls.o1,
				"content": "<p>Please <b>check</b> this</p>",
			}
		).insert(ignore_permissions=True)
		frappe.db.commit()

	def events(self, user: str, name: str | None = None):
		return run(user, "get_activity", {"doctype": ORDER, "name": name or self.o1})

	def test_changes_comments_and_creation(self):
		result = self.events(USER_A)
		self.assertTrue(result.ok, result)
		kinds = {e["type"] for e in result.data["events"]}
		self.assertTrue({"change", "comment", "created"} <= kinds)
		text = " ".join(e["text"] for e in result.data["events"])
		self.assertIn("Title: Order one to Order one renamed", text)
		self.assertIn("Please check this", text)
		self.assertNotIn("<b>", text)
		self.assertTrue(result.data["changes_tracked"])
		self.assertTrue(all(e["when"] for e in result.data["events"]))

	def test_level_one_change_is_invisible_to_a_plain_reader(self):
		self.assertIn("Margin", " ".join(e["text"] for e in self.events(USER_A).data["events"]))
		b_text = " ".join(e["text"] for e in self.events(USER_B).data["events"])
		self.assertNotIn("Margin", b_text)
		self.assertIn("Status", b_text)

	def test_denied_for_unreadable_documents(self):
		self.assertEqual(self.events(USER_B, self.o4).error_code, "not_found_or_denied")
		self.assertEqual(self.events(USER_C).error_code, "not_found_or_denied")

	def test_limit_and_hostile_arguments(self):
		result = run(USER_A, "get_activity", {"doctype": ORDER, "name": self.o1, "limit": 1})
		self.assertEqual(len(result.data["events"]), 1)
		self.assertTrue(result.data["has_more"])
		self.assertFalse(run(USER_A, "get_activity", {"doctype": "Compass Settings", "name": "x"}).ok)
		self.assertFalse(run(USER_A, "get_activity", {"doctype": ORDER, "name": self.o1, "limit": 99}).ok)
