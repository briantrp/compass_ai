"""Security of write proposals: owner, permissions, restrictions, staleness, forged rows."""

from __future__ import annotations

import frappe

from compass_ai.api import actions as api
from compass_ai.tests.action_case import OTHER, OWNER, PRIV, SUBMITTABLE, ActionCase, set_switch
from compass_ai.tests.helpers import allow_records, as_user, make_user

ACTION = "Compass Action"


class TestOwnership(ActionCase):
	def test_other_user_cannot_see_or_decide(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "N"})
		for user in (OTHER, "Administrator"):
			with as_user(user):
				for fn in (api.get_action, api.approve, api.reject):
					with self.assertRaises(frappe.PermissionError):
						fn(name)
				self.assertEqual(api.list_actions(conversation="conv-1"), [])
		with as_user(OTHER):
			self.assertEqual(frappe.get_list(ACTION, filters={"name": name}), [])
			self.assertFalse(frappe.has_permission(ACTION, "read", doc=name))
		self.assertEqual(frappe.db.get_value(ACTION, name, "status"), "pending")

	def test_owner_cannot_read_the_stored_values_over_rest(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "N"})
		with as_user(OWNER):
			row = frappe.get_doc(ACTION, name)
			row.check_permission("read")
			row.apply_fieldlevel_read_permissions()
		self.assertFalse(row.get("payload"))
		self.assertFalse(row.get("preview"))

	def test_rows_cannot_be_forged_or_changed_over_rest(self):
		from frappe import client

		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "N"})
		forged = {
			"doctype": ACTION,
			"tool": "update_document",
			"status": "pending",
			"owner": OWNER,
			"payload": "{}",
			"flags": {"ignore_permissions": True, "ignore_validate": True},
		}
		for user in (OWNER, "Administrator"):
			with as_user(user):
				for attempt in (
					lambda: client.insert(dict(forged)),
					lambda: client.set_value(ACTION, name, "payload", "{}"),
					lambda: client.set_value(ACTION, name, "status", "pending"),
					lambda: client.delete(ACTION, name),
				):
					with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
						attempt()
		self.assertEqual(frappe.db.count(ACTION, {"owner": OWNER}), 1)
		self.assertIn('"title": "N"', frappe.db.get_value(ACTION, name, "payload"))


class TestRights(ActionCase):
	def refused(self, tool: str, args: dict, code: str, user: str = OWNER):
		result = self.call(tool, args, user)
		self.assertEqual((result.ok, result.error_code, result.action), (False, code, ""), result.data)

	def update_args(self, doc, **changes) -> dict:
		return {"doctype": doc.doctype, "name": doc.name, "changes": changes}

	def test_no_permission_on_the_document(self):
		doc = self.make_doc()
		make_user("act-none@example.com", ("Compass User",))
		for tool, args in (
			("update_document", self.update_args(doc, title="N")),
			("add_comment", {"doctype": self.parent, "name": doc.name, "text": "x"}),
			("create_draft", {"doctype": self.parent, "values": {"title": "x"}}),
		):
			self.refused(tool, args, "not_found_or_denied", "act-none@example.com")

	def test_missing_and_configuration_doctypes(self):
		doc = self.make_doc()
		self.refused(
			"update_document",
			{"doctype": self.parent, "name": "nope", "changes": {"title": "x"}},
			"not_found_or_denied",
		)
		for doctype in ("User", "Compass Action", "Server Script", "Nope"):
			self.refused(
				"create_draft",
				{"doctype": doctype, "values": {"title": "x"}},
				"not_found_or_denied",
				"Administrator",
			)
		self.assertTrue(doc)

	def test_permlevel(self):
		doc = self.make_doc()
		self.refused("update_document", self.update_args(doc, secret_note="x"), "field_not_available")
		name = self.propose_update(doc, {"secret_note": "x"}, PRIV)
		make_user(PRIV, ("Compass User", self.base))  # the level is taken away before approval
		done = self.approve(name, PRIV)
		self.assertEqual((done["status"], done["changes"]), ("failed", []))
		self.assertFalse(frappe.db.get_value(self.parent, doc.name, "secret_note"))

	def test_blocked_and_password_fields(self):
		doc = self.make_doc()
		self.refused("update_document", self.update_args(doc, api_secret="x"), "field_not_available")
		name = self.propose_update(doc, {"blocked_field": "x"})
		settings = frappe.get_doc("Compass Settings")
		settings.append("field_blocks", {"document_type": self.parent, "fieldname": "blocked_field"})
		settings.flags.ignore_permissions = True
		settings.save()
		set_switch(True)
		self.refused("update_document", self.update_args(doc, blocked_field="y"), "field_not_available")
		self.assertEqual(self.approve(name)["status"], "failed")
		self.assertFalse(frappe.db.get_value(self.parent, doc.name, "blocked_field"))

	def test_permission_taken_away_before_approval(self):
		doc = self.make_doc()
		name = self.propose_update(doc, {"title": "N"})
		make_user(OWNER, ("Compass User",))
		done = self.approve(name)
		self.assertEqual((done["status"], done["changes"]), ("failed", []))
		self.assertEqual(self.title_of(doc), "Old title")

	def test_restrictions_at_proposal_and_approval(self):
		rules = (
			{"restriction_type": "Tool", "tool": "update_document"},
			{"restriction_type": "Write", "document_type": self.parent},
			{"restriction_type": "Field", "document_type": self.parent, "fieldname": "title"},
		)
		for rule in rules:
			with self.subTest(rule["restriction_type"]):
				doc = self.make_doc()
				name = self.propose_update(doc, {"title": "N"})
				row = frappe.get_doc({"doctype": "Compass Restriction", "role": self.base, **rule}).insert()
				result = self.call("update_document", self.update_args(doc, title="M"))
				self.assertFalse(result.ok)
				self.assertEqual(self.approve(name)["status"], "failed")
				self.assertEqual(self.title_of(doc), "Old title")
				frappe.delete_doc("Compass Restriction", row.name)

	def test_document_changed_after_the_proposal(self):
		doc = self.make_doc()
		update = self.propose_update(doc, {"title": "N"})
		comment = self.call("add_comment", {"doctype": self.parent, "name": doc.name, "text": "x"}).action
		frappe.db.set_value(self.parent, doc.name, "title", "Changed by someone")
		for name in (update, comment):
			self.assertEqual(self.approve(name)["status"], "failed")
		self.assertEqual(self.title_of(doc), "Changed by someone")

	def test_redaction_placeholders(self):
		doc = self.make_doc()
		self.refused("update_document", self.update_args(doc, title="[redacted: IBAN]"), "redacted_value")
		self.refused(
			"add_comment",
			{"doctype": self.parent, "name": doc.name, "text": "key [Redacted: x]"},
			"redacted_value",
		)

	def test_submitted_documents(self):
		doc = self.make_doc(SUBMITTABLE)
		name = self.propose_update(doc, {"title": "N"})
		frappe.db.set_value(SUBMITTABLE, doc.name, "docstatus", 1, update_modified=False)
		self.assertEqual(self.approve(name)["status"], "failed")
		self.refused("update_document", self.update_args(doc, title="M"), "submitted")
		self.assertEqual(self.title_of(doc), "Old title")

	def test_link_to_an_unreadable_record(self):
		target = frappe.get_doc({"doctype": self.names["target"], "title": "act-hidden"}).insert()
		doc = self.make_doc()
		self.refused("update_document", self.update_args(doc, target=target.name), "invalid_arguments")
		self.assertTrue(self.call("update_document", self.update_args(doc, target=target.name), PRIV).ok)

	def test_app_record_switch(self):
		allow_records(self)  # no app switched on
		self.refused(
			"create_draft", {"doctype": "ToDo", "values": {"description": "x"}}, "not_found_or_denied"
		)
