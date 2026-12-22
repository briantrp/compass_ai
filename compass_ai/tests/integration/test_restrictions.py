"""Restrictions per role: user A carries the restricted role, user B does not. Every path that reads a
document must show the difference."""

from __future__ import annotations

from unittest.mock import patch

import frappe

from compass_ai import field_access, restrictions
from compass_ai.chat import context, page_context
from compass_ai.rag import retriever
from compass_ai.rag.store import ScoredChunk
from compass_ai.summary import next_steps, service
from compass_ai.tests.factories import _ensure_role
from compass_ai.tests.helpers import allow_records, as_user
from compass_ai.tests.more_tools_case import ORDER, MoreToolsCase, run
from compass_ai.tests.tool_fixtures import (
	ITEM,
	LINE,
	PARTY,
	PARTY_ONE,
	ROLE_READER,
	USER_A,
	USER_B,
	make_item,
)
from compass_ai.tests.tool_fixtures_more import REPORT, make_builder_report, make_order
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context
from compass_ai.types import Chunk

ROLE = "Toolfix Restricted"
SECRET = "sentinel-restricted-note"


def rule(restriction_type: str, *, role: str = ROLE, **target) -> str:
	doc = frappe.get_doc(
		{"doctype": "Compass Restriction", "role": role, "restriction_type": restriction_type, **target}
	)
	doc.insert(ignore_permissions=True)
	frappe.db.commit()
	return doc.name


def deny_field(doctype: str, fieldname: str) -> str:
	return rule("Field", document_type=doctype, fieldname=fieldname)


class RestrictionCase(MoreToolsCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_ensure_role(ROLE)
		frappe.get_doc("User", USER_A).add_roles(ROLE)
		cls.secret_order = make_order("Order secret", PARTY_ONE, 70, note=SECRET)
		cls.item = make_item("Lined item", PARTY_ONE, lines=[{"text": SECRET}])
		make_builder_report()
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.db.delete("Compass Restriction", {"role": ("in", (ROLE, ROLE_READER, "All"))})
		frappe.db.commit()

	def tearDown(self):
		frappe.db.rollback()
		frappe.db.delete("Compass Restriction", {"role": ("in", (ROLE, ROLE_READER, "All"))})
		frappe.db.commit()

	def get(self, user: str, name: str | None = None) -> dict:
		result = run(user, "get_record", {"doctype": ORDER, "name": name or self.secret_order})
		self.assertTrue(result.ok, result)
		return result.data


class TestRules(RestrictionCase):
	def test_rules_apply_to_the_role_only(self):
		deny_field(ORDER, "note")
		rule("Write", document_type=ORDER)
		rule("Tool", tool="count_records")
		self.assertEqual(restrictions.denied_fields(USER_A, ORDER), {"note"})
		self.assertEqual(restrictions.denied_tools(USER_A), {"count_records"})
		self.assertTrue(restrictions.write_denied(USER_A, ORDER))
		self.assertEqual(restrictions.denied_fields(USER_B, ORDER), set())
		self.assertEqual(restrictions.denied_tools(USER_B), set())
		self.assertFalse(restrictions.write_denied(USER_B, ORDER))

	def test_one_denied_role_is_enough_and_nobody_is_exempt(self):
		rule("Tool", tool="count_records", role="All")
		for user in (USER_A, USER_B, "Administrator"):
			self.assertIn("count_records", restrictions.denied_tools(user), user)

	def test_validation(self):
		for kind, target in (
			("Tool", {}),
			("Tool", {"tool": "no_such_tool"}),
			("Field", {"document_type": ORDER, "fieldname": "nope"}),
			("Write", {}),
		):
			with self.assertRaises(frappe.ValidationError, msg=(kind, target)):
				rule(kind, **target)
		deny_field(ORDER, "note")
		with self.assertRaises(frappe.ValidationError):
			deny_field(ORDER, "note")

	def test_plain_users_cannot_touch_rules(self):
		for ptype in ("read", "create", "write", "delete"):
			self.assertFalse(frappe.has_permission("Compass Restriction", ptype, user=USER_A), ptype)


class TestTools(RestrictionCase):
	def test_denied_tool_is_not_offered_and_refused(self):
		rule("Tool", tool="get_record")
		self.assertNotIn("get_record", {s.name for s in registry.offered(False, USER_A)})
		self.assertIn("get_record", {s.name for s in registry.offered(False, USER_B)})
		with as_user(USER_A):
			self.assertNotIn("get_record", {s.name for s in next_steps.read_tools(False)})
		args = {"doctype": ORDER, "name": self.secret_order}
		self.assertEqual(run(USER_A, "get_record", args).error_code, "policy_denied")
		self.assertTrue(run(USER_B, "get_record", args).ok)

	def test_record_tools_drop_and_refuse_the_field(self):
		deny_field(ORDER, "note")
		self.assertNotIn(SECRET, str(self.get(USER_A)))
		self.assertIn(SECRET, str(self.get(USER_B)))
		for tool, args in (
			("search_records", {"fields": ["note"]}),
			("search_records", {"filters": {"note": SECRET}}),
			("search_records", {"sort_by": "note"}),
			("count_records", {"filters": {"note": SECRET}}),
			("aggregate_records", {"group_by": "note"}),
		):
			result = run(USER_A, tool, {"doctype": ORDER, **args})
			self.assertEqual(result.error_code, "field_not_available", (tool, args))
		self.assertNotIn("note", str(run(USER_A, "describe_doctype", {"doctype": ORDER}).data["fields"]))
		self.assertIn("note", str(run(USER_B, "describe_doctype", {"doctype": ORDER}).data["fields"]))

	def test_child_field_and_whole_table(self):
		for doctype, fieldname in ((LINE, "text"), (ITEM, "lines")):
			frappe.db.delete("Compass Restriction", {"role": ROLE})
			deny_field(doctype, fieldname)
			args = {"doctype": ITEM, "name": self.item}
			self.assertNotIn(SECRET, str(run(USER_A, "get_record", args).data), fieldname)
			self.assertIn(SECRET, str(run(USER_B, "get_record", args).data), fieldname)

	def test_keyword_search_cannot_probe_a_restricted_value(self):
		deny_field(ORDER, "note")
		meta_class = type(frappe.get_meta(ORDER))

		def search_fields(meta):
			return [meta.get_field("note")] if meta.name == ORDER else []

		hit = [{"name": self.secret_order}]
		args = {"doctype": ORDER, "text": SECRET}
		with patch.object(meta_class, "get_global_search_fields", autospec=True, side_effect=search_fields):
			with patch("compass_ai.tools.keyword.global_search", return_value=hit):
				self.assertEqual(run(USER_A, "search_records", args).data["rows"], [])
				self.assertEqual(len(run(USER_B, "search_records", args).data["rows"]), 1)

	def test_amounts_without_their_currency_are_not_summed(self):
		deny_field(ORDER, "currency")
		args = {"doctype": ORDER, "function": "sum", "field": "amount"}
		self.assertEqual(run(USER_A, "aggregate_records", args).error_code, "invalid_arguments")
		self.assertTrue(run(USER_B, "aggregate_records", args).ok)
		self.assertNotIn("CHF", str(self.get(USER_A)["fields"]))

	def test_activity_hides_changes_of_the_field(self):
		name = make_order("Order changed", PARTY_ONE, 5, note="before")
		doc = frappe.get_doc(ORDER, name)
		doc.note = SECRET
		doc.save(ignore_permissions=True, ignore_version=False)  # tests skip Version rows by default
		frappe.db.commit()
		deny_field(ORDER, "note")
		args = {"doctype": ORDER, "name": name}
		self.assertNotIn(SECRET, str(run(USER_A, "get_activity", args).data))
		self.assertIn(SECRET, str(run(USER_B, "get_activity", args).data))

	def test_linked_documents_through_a_restricted_link(self):
		deny_field(ORDER, "customer")
		args = {"doctype": PARTY, "name": PARTY_ONE, "linked_doctype": ORDER}
		self.assertEqual(run(USER_A, "get_linked_documents", args).data["linked"], [])
		self.assertTrue(run(USER_B, "get_linked_documents", args).data["linked"])

	def test_my_work(self):
		allow_records(self, "frappe")
		for user in (USER_A, USER_B):
			frappe.get_doc(
				{"doctype": "ToDo", "allocated_to": user, "description": f"Toolfix {SECRET}"}
			).insert(ignore_permissions=True)
		frappe.db.commit()
		deny_field("ToDo", "description")
		self.assertNotIn(SECRET, str(run(USER_A, "get_my_work", {}).data))
		self.assertIn(SECRET, str(run(USER_B, "get_my_work", {}).data))


class TestReportsRestricted(RestrictionCase):
	def test_builder_report(self):
		deny_field(ORDER, "amount")
		a = run(USER_A, "run_report", {"report": REPORT})
		self.assertTrue(a.ok, a)
		self.assertNotIn("Amount", a.data["table"])
		self.assertIn("Amount", run(USER_B, "run_report", {"report": REPORT}).data["table"])

	def _script_report(self, user: str, ref_doctype: str):
		doc = frappe._dict(
			name="Fake Report", report_type="Script Report", is_standard="Yes", ref_doctype=ref_doctype
		)
		result = {
			"columns": [{"fieldname": "title", "label": "Title"}, {"fieldname": "note", "label": "Note"}],
			"result": [{"title": "t", "note": SECRET}],
		}
		with patch("compass_ai.tools.reports.get_report_doc", return_value=doc):
			with patch("compass_ai.tools.reports.run", return_value=result):
				return run(user, "run_report", {"report": "Fake Report"})

	def test_script_report_of_a_restricted_doctype_does_not_run(self):
		deny_field(LINE, "text")
		self.assertEqual(self._script_report(USER_A, ITEM).error_code, "not_found_or_denied")
		self.assertTrue(self._script_report(USER_B, ITEM).ok)

	def test_joined_column_of_another_doctype_is_dropped_by_name(self):
		deny_field(ORDER, "note")
		self.assertNotIn(SECRET, str(self._script_report(USER_A, ITEM).data))
		self.assertIn(SECRET, str(self._script_report(USER_B, ITEM).data))


class TestPromptPaths(RestrictionCase):
	"""Page context, conversation context, summary and next steps share the snapshot."""

	def test_page_and_conversation_context_and_summary_input(self):
		deny_field(ORDER, "note")
		ref = page_context.PageRef(ORDER, self.secret_order)
		conv = frappe._dict(context_doctype=ORDER, context_name=self.secret_order)
		for user, sees in ((USER_A, False), (USER_B, True)):
			with as_user(user):
				page = page_context.build(ref, user).block.text
				conversation = context.build_context(conv, user)[0].text
				snap = field_access.snapshot(ORDER, self.secret_order, user)
				data = service.build_input(service.flatten(snap)).text
			for text in (page, conversation, data):
				self.assertEqual(SECRET in text, sees, user)

	def test_tool_context_carries_the_restriction_for_consumer_tools(self):
		deny_field(ORDER, "note")
		self.assertIn((ORDER, "note"), field_access.blocks(USER_A))
		self.assertNotIn((ORDER, "note"), field_access.blocks(USER_B))
		self.assertNotIn((ORDER, "note"), field_access.blocks())
		self.assertEqual(new_tool_context(USER_A, "", "", field_access.blocks(USER_A)).user, USER_A)


class TestSearchHits(RestrictionCase):
	def _hits(self, user: str, path: str) -> int:
		doctype, name = (ITEM, self.item) if "." in path else (ORDER, self.secret_order)
		chunk = Chunk("c1", "app", doctype, name, path, "d", SECRET)
		state = frappe._dict(rag="on", kind="active")
		with (
			as_user(user),
			patch("compass_ai.providers.ai_state", return_value=state),
			patch("compass_ai.providers.rag_apps", return_value=frozenset({"app"})),
			patch.object(retriever, "_embed_query", return_value=[1.0]),
			patch("compass_ai.rag.store.search", return_value=[ScoredChunk(chunk, 1.0)]),
		):
			return len(retriever.retrieve("q", user).hits)

	def test_indexed_field_child_field_and_table(self):
		for target, path in (
			((ORDER, "note"), "note"),
			((LINE, "text"), "lines.1.text"),
			((ITEM, "lines"), "lines.1.text"),
		):
			frappe.db.delete("Compass Restriction", {"role": ROLE})
			deny_field(*target)
			self.assertEqual((self._hits(USER_A, path), self._hits(USER_B, path)), (0, 1), target)
