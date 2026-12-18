from __future__ import annotations

import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.field_rules import LINK_MASK
from compass_ai.tests.helpers import as_user
from compass_ai.tests.tool_fixtures import (
	ITEM,
	PARTY_ONE,
	PARTY_TWO,
	USER_A,
	USER_B,
	USER_C,
	drop_tool_data,
	make_item,
	make_tool_doctypes,
	make_tool_users,
)
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context


def run(user: str, tool: str, args: dict, ctx=None):
	"""Full path through the registry, as the chat loop calls it."""
	with as_user(user):
		ctx = ctx or new_tool_context(user, "c", "m", frozenset())
		return registry.call(tool, json.dumps(args), ctx), ctx


class ToolCase(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_tool_doctypes()
		make_tool_users()
		cls.p1_item = make_item(
			"Alpha <b>bold</b>",
			PARTY_ONE,
			note="<p>hello</p>",
			secret="level one only",
			token="pw-secret",
			other_party=PARTY_TWO,
			lines=[{"text": f"line {i}"} for i in range(25)],
		)
		cls.p2_item = make_item("Beta", PARTY_TWO, secret="hidden two")
		frappe.db.commit()  # read_only() in the registry needs a clean transaction

	@classmethod
	def tearDownClass(cls):
		drop_tool_data()
		super().tearDownClass()

	def setUp(self):
		frappe.db.rollback()
		registry.clear_catalog_cache()


class TestSearchRecords(ToolCase):
	def test_two_users_role_and_user_permission(self):
		a, _ = run(USER_A, "search_records", {"doctype": ITEM})
		self.assertTrue(a.ok)
		self.assertEqual({r["name"] for r in a.data["rows"]}, {self.p1_item, self.p2_item})
		b, _ = run(USER_B, "search_records", {"doctype": ITEM})
		self.assertEqual([r["name"] for r in b.data["rows"]], [self.p1_item])
		c, _ = run(USER_C, "search_records", {"doctype": ITEM})
		self.assertEqual((c.ok, c.error_code), (False, "not_found_or_denied"))

	def test_default_fields_and_html_free(self):
		a, _ = run(
			USER_A, "search_records", {"doctype": ITEM, "limit": 1, "sort_by": "title", "sort_order": "asc"}
		)
		row = a.data["rows"][0]
		self.assertEqual(row["title"], "Alpha bold")
		self.assertNotIn("token", row)
		self.assertNotIn("secret", row)
		self.assertTrue(a.data["has_more"])

	def test_forbidden_and_unknown_fields_same_error(self):
		results = []
		for field in ("secret", "token", "nope_field"):
			for where in ({"fields": [field]}, {"filters": {field: "x"}}, {"sort_by": field}):
				r, _ = run(USER_B, "search_records", {"doctype": ITEM, **where})
				self.assertEqual((r.ok, r.error_code), (False, "field_not_available"))
				results.append(r.data.replace(field, "F"))
		self.assertEqual(len(set(results)), 1)

	def test_level1_user_may_read_secret_but_never_the_password(self):
		r, _ = run(USER_A, "search_records", {"doctype": ITEM, "fields": ["secret"]})
		self.assertTrue(r.ok)
		self.assertIn("level one only", json.dumps(r.data))
		r, _ = run(USER_A, "search_records", {"doctype": ITEM, "fields": ["token"]})
		self.assertEqual(r.error_code, "field_not_available")

	def test_hostile_arguments(self):
		bad = [
			{"doctype": "Compass Settings"},
			{"doctype": "Flow Thing"},
			{"doctype": "Toolfix Line"},
			{"doctype": "DocType"[:0] + "Nope Doctype"},
			{"doctype": ITEM, "limit": 500},
			{"doctype": ITEM, "filters": {"owner.name": "x"}},
			{"doctype": ITEM, "filters": {"title": ["regexp", "x"]}},
			{"doctype": ITEM, "sort_by": "title; drop table x"},
			{"doctype": ITEM, "filters": {f"f{i}": 1 for i in range(9)}},
			{"doctype": ITEM, "filters": {"title": "x" * 201}},
		]
		for args in bad:
			r, _ = run(USER_A, "search_records", args)
			self.assertFalse(r.ok, args)

	def test_single_doctype_is_refused(self):
		r, _ = run("Administrator", "search_records", {"doctype": "System Settings"})
		self.assertFalse(r.ok)

	def _share(self, user: str) -> None:
		frappe.get_doc(
			{
				"doctype": "DocShare",
				"user": user,
				"share_doctype": ITEM,
				"share_name": self.p2_item,
				"read": 1,
			}
		).insert(ignore_permissions=True)
		frappe.db.commit()

	def _unshare(self, user: str) -> None:
		frappe.db.delete("DocShare", {"user": user, "share_doctype": ITEM})
		frappe.db.commit()

	def test_share_and_revocation_between_calls(self):
		names = lambda r: {x["name"] for x in r.data["rows"]}  # noqa: E731
		self.addCleanup(self._unshare, USER_B)
		self.addCleanup(self._unshare, USER_C)
		self.assertEqual(
			run(USER_C, "search_records", {"doctype": ITEM})[0].error_code, "not_found_or_denied"
		)
		# Frappe lets a share open the DocType for that user, but only for the shared document
		self._share(USER_C)
		self.assertEqual(names(run(USER_C, "search_records", {"doctype": ITEM})[0]), {self.p2_item})
		self._share(USER_B)
		self.assertEqual(
			names(run(USER_B, "search_records", {"doctype": ITEM})[0]), {self.p1_item, self.p2_item}
		)
		self._unshare(USER_B)
		self.assertEqual(names(run(USER_B, "search_records", {"doctype": ITEM})[0]), {self.p1_item})
		self._unshare(USER_C)
		self.assertEqual(
			run(USER_C, "search_records", {"doctype": ITEM})[0].error_code, "not_found_or_denied"
		)

	def test_keyword_uses_names_only(self):
		hits = [{"name": self.p1_item, "doctype": ITEM, "content": "TOP SECRET CONTENT", "rank": 1.0}]
		with patch("compass_ai.tools.records.global_search", return_value=hits) as gs:
			r, _ = run(USER_B, "search_records", {"doctype": ITEM, "text": "alpha & beta"})
		self.assertNotIn("TOP SECRET", json.dumps(r.data))
		self.assertEqual([x["name"] for x in r.data["rows"]], [self.p1_item])
		self.assertNotIn("&", gs.call_args.kwargs["text"])
		with patch("compass_ai.tools.records.global_search", return_value=[]):
			r, _ = run(USER_A, "search_records", {"doctype": ITEM, "text": "zzz"})
		self.assertEqual(r.data["rows"], [])


class TestGetRecord(ToolCase):
	def test_two_users_same_answer_for_denied_and_missing(self):
		a, _ = run(USER_A, "get_record", {"doctype": ITEM, "name": self.p2_item})
		self.assertTrue(a.ok)
		denied, _ = run(USER_B, "get_record", {"doctype": ITEM, "name": self.p2_item})
		missing, _ = run(USER_B, "get_record", {"doctype": ITEM, "name": "does-not-exist"})
		self.assertEqual(denied, missing)
		self.assertEqual(denied.error_code, "not_found_or_denied")
		self.assertEqual(
			run(USER_C, "get_record", {"doctype": ITEM, "name": self.p1_item})[0].error_code,
			"not_found_or_denied",
		)

	def test_fields_tables_html_and_length(self):
		frappe.db.set_value(ITEM, self.p1_item, "note", "<p>" + "x" * 3000 + "</p>")
		frappe.db.commit()
		a, ctx = run(USER_A, "get_record", {"doctype": ITEM, "name": self.p1_item})
		fields = a.data["fields"]
		self.assertEqual(fields["title"], "Alpha bold")
		self.assertEqual(fields["secret"], "level one only")
		self.assertNotIn("token", fields)
		self.assertLessEqual(len(fields["note"]), 2003)
		self.assertNotIn("<", fields["note"])
		self.assertLessEqual(len(a.data["tables"]["lines"]["rows"]), 20)
		self.assertTrue(a.data["tables"]["lines"]["truncated"])
		self.assertNotIn("pw-secret", json.dumps(a.data))
		self.assertEqual(a.data["source_n"], 1)
		self.assertEqual(ctx.sources.as_list()[0].label, "Alpha bold")

	def test_level1_field_missing_for_b(self):
		b, _ = run(USER_B, "get_record", {"doctype": ITEM, "name": self.p1_item})
		self.assertNotIn("secret", b.data["fields"])
		self.assertNotIn("level one only", json.dumps(b.data))

	def test_unreadable_link_masked_and_no_source_for_denied(self):
		b, ctx = run(USER_B, "get_record", {"doctype": ITEM, "name": self.p1_item})
		self.assertEqual(b.data["fields"]["other_party"], LINK_MASK)
		self.assertEqual(b.data["fields"]["party"], PARTY_ONE)
		denied, ctx2 = run(USER_B, "get_record", {"doctype": ITEM, "name": self.p2_item})
		self.assertFalse(denied.ok)
		self.assertEqual(ctx2.sources.as_list(), ())
		rows, _ = run(USER_B, "search_records", {"doctype": ITEM, "fields": ["other_party"]})
		self.assertEqual(rows.data["rows"][0]["other_party"], LINK_MASK)


class TestCountRecords(ToolCase):
	def test_b_count_is_below_total(self):
		a, _ = run(USER_A, "count_records", {"doctype": ITEM})
		b, _ = run(USER_B, "count_records", {"doctype": ITEM})
		self.assertEqual((a.data["count"], b.data["count"]), (2, 1))
		self.assertEqual(set(b.data), {"doctype", "count"})

	def test_filters_and_forbidden_field(self):
		a, _ = run(USER_A, "count_records", {"doctype": ITEM, "filters": {"title": ["like", "Beta%"]}})
		self.assertEqual(a.data["count"], 1)
		r, _ = run(USER_B, "count_records", {"doctype": ITEM, "filters": {"secret": "hidden two"}})
		self.assertEqual(r.error_code, "field_not_available")
		r, _ = run(USER_C, "count_records", {"doctype": ITEM})
		self.assertEqual(r.error_code, "not_found_or_denied")
