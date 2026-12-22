"""create_draft with child table rows: the same field rules apply to every column of every row."""

from __future__ import annotations

import frappe

from compass_ai.api import actions as api
from compass_ai.tests.action_case import OWNER, PRIV, ActionCase
from compass_ai.tests.factories import _ensure_doctype
from compass_ai.tests.helpers import as_user
from compass_ai.tests.perm_support import settings_override
from compass_ai.tools.catalog import describe_doctype
from compass_ai.tools.context import new_tool_context

ORDER, LINE = "Actiontest Order", "Actiontest Order Line"
ROWS = [{"item": "Hosting", "qty": 2.0}, {"item": "Support", "qty": 1.0}]


class TestDraftRows(ActionCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_ensure_doctype(
			LINE,
			[
				{"fieldname": "item", "fieldtype": "Data", "label": "Item", "reqd": 1},
				{"fieldname": "qty", "fieldtype": "Float", "label": "Qty", "in_list_view": 1},
				{"fieldname": "margin", "fieldtype": "Float", "label": "Margin", "permlevel": 1},
				{"fieldname": "who", "fieldtype": "Link", "label": "Who", "options": "User"},
			],
			istable=1,
		)
		base, priv = cls.names["base"], cls.names["priv"]
		_ensure_doctype(
			ORDER,
			[
				{"fieldname": "title", "fieldtype": "Data", "label": "Title"},
				{"fieldname": "lines", "fieldtype": "Table", "label": "Lines", "options": LINE},
			],
			permissions=[
				{"role": base, "read": 1, "write": 1, "create": 1},
				{"role": priv, "read": 1, "write": 1, "create": 1},
				{"role": priv, "read": 1, "write": 1, "permlevel": 1},
			],
		)
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		self.addCleanup(self._drop_leftovers)

	def _drop_leftovers(self) -> None:
		# settings_override commits, and with it the proposals and documents of the test
		frappe.db.delete("Compass Action", {"reference_doctype": ORDER})
		frappe.db.delete(ORDER)
		frappe.db.delete(LINE)
		frappe.db.commit()

	def draft(self, rows: object, user: str = OWNER):
		args = {"doctype": ORDER, "values": {"title": "Order", "lines": rows}}
		return self.call("create_draft", args, user)

	def preview(self, name: str) -> dict:
		with as_user(OWNER):
			changes = api.get_action(name)["changes"]
		return next(c for c in changes if c["fieldname"] == "lines")

	def test_proposal_shows_every_row_and_approval_creates_them(self):
		before = frappe.db.count(ORDER)
		result = self.draft(ROWS)
		self.assertTrue(result.ok, result.data)
		self.assertEqual(frappe.db.count(ORDER), before)
		change = self.preview(result.action)
		self.assertEqual((change["fieldtype"], change["new"]), ("Table", ROWS))
		self.assertEqual([c["fieldname"] for c in change["columns"]], ["item", "qty"])
		done = self.approve(result.action)
		self.assertEqual((done["status"], done["error"]), ("executed", ""))
		doc = frappe.get_doc(ORDER, done["reference_name"])
		self.assertEqual([(r.item, r.qty) for r in doc.lines], [("Hosting", 2.0), ("Support", 1.0)])

	def test_column_above_the_users_permlevel_is_refused(self):
		result = self.draft([{"item": "x", "margin": 1.0}])
		self.assertEqual(result.error_code, "field_not_available")
		self.assertTrue(self.draft([{"item": "x", "margin": 1.0}], PRIV).ok)

	def test_unknown_and_blocked_columns_look_the_same(self):
		self.assertEqual(self.draft([{"item": "x", "nope": 1}]).error_code, "field_not_available")
		with settings_override(field_blocks=[{"document_type": LINE, "fieldname": "qty"}]):
			self.assertEqual(self.draft([{"item": "x", "qty": 1.0}]).error_code, "field_not_available")

	def test_blocked_table_closes_all_rows(self):
		with settings_override(field_blocks=[{"document_type": ORDER, "fieldname": "lines"}]):
			self.assertEqual(self.draft(ROWS).error_code, "field_not_available")

	def test_link_in_a_row_to_an_unreadable_record_is_refused(self):
		result = self.draft([{"item": "x", "who": "Administrator"}])
		self.assertEqual(result.error_code, "invalid_arguments")

	def test_bad_shapes_are_refused(self):
		for rows in ([], "Hosting", [["Hosting"]], [{}], [{"item": "x"}] * 21):
			self.assertEqual(self.draft(rows).error_code, "invalid_arguments", rows)

	def test_preview_drops_a_column_blocked_after_the_proposal(self):
		name = self.draft(ROWS).action
		with settings_override(field_blocks=[{"document_type": LINE, "fieldname": "qty"}]):
			change = self.preview(name)
		self.assertEqual([c["fieldname"] for c in change["columns"]], ["item"])
		self.assertEqual(change["new"], [{"item": "Hosting"}, {"item": "Support"}])

	def test_rows_of_an_existing_document_cannot_be_changed(self):
		doc = self.make_doc(ORDER, lines=[{"item": "Old"}])
		args = {"doctype": ORDER, "name": doc.name, "changes": {"lines": ROWS}}
		self.assertEqual(self.call("update_document", args).error_code, "field_not_available")

	def test_approval_with_an_edited_title_keeps_the_rows(self):
		name = self.draft(ROWS).action
		done = self.approve(name, payload={"values": {"title": "Edited", "lines": ROWS}})
		self.assertEqual(done["status"], "executed", done["error"])
		self.assertEqual(len(frappe.get_doc(ORDER, done["reference_name"]).lines), 2)

	def test_describe_names_the_columns_the_user_may_fill(self):
		# the handler itself: a read tool through the registry needs a committed transaction
		with as_user(OWNER):
			ctx = new_tool_context(OWNER, "c", "m", frozenset())
			table = describe_doctype(ctx, {"doctype": ORDER})["data"]["child_tables"][0]
		self.assertEqual(table["field"], "lines")
		self.assertIn("item (Data, required)", table["columns"])
		self.assertIn("qty (Float)", table["columns"])
		self.assertNotIn("margin", table["columns"])
