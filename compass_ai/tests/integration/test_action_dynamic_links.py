"""Dynamic links in new drafts: the type and the record must both be open to the user."""

from __future__ import annotations

import frappe

from compass_ai.tests.action_case import ActionCase
from compass_ai.tests.factories import _ensure_doctype

NOTE, REF = "Actiontest Note", "Actiontest Note Ref"
LINK_FIELDS = [
	{"fieldname": "ref_type", "fieldtype": "Link", "label": "Type", "options": "DocType"},
	{"fieldname": "ref_name", "fieldtype": "Dynamic Link", "label": "Record", "options": "ref_type"},
]


class TestDraftDynamicLinks(ActionCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_ensure_doctype(REF, LINK_FIELDS, istable=1)
		_ensure_doctype(
			NOTE,
			[
				{"fieldname": "title", "fieldtype": "Data", "label": "Title"},
				*LINK_FIELDS,
				{"fieldname": "refs", "fieldtype": "Table", "label": "Refs", "options": REF},
			],
			permissions=[{"role": cls.base, "read": 1, "write": 1, "create": 1}],
		)
		frappe.db.commit()

	def draft(self, **values):
		return self.call("create_draft", {"doctype": NOTE, "values": {"title": "N", **values}})

	def test_link_to_a_readable_record_in_the_document_and_in_a_row(self):
		target = self.make_doc().name
		link = {"ref_type": self.parent, "ref_name": target}
		result = self.draft(**link, refs=[link])
		self.assertTrue(result.ok, result.data)
		done = self.approve(result.action)
		self.assertEqual((done["status"], done["error"]), ("executed", ""))
		doc = frappe.get_doc(NOTE, done["reference_name"])
		self.assertEqual((doc.ref_name, doc.refs[0].ref_name), (target, target))

	def test_record_the_user_may_not_read_is_refused(self):
		result = self.draft(ref_type="User", ref_name="Administrator")
		self.assertEqual(result.error_code, "invalid_arguments")

	def test_type_the_user_may_not_read_is_refused(self):
		for doctype in ("Server Script", "Compass Settings", "No such thing"):
			self.assertEqual(self.draft(ref_type=doctype).error_code, "invalid_arguments", doctype)

	def test_record_without_its_type_is_refused(self):
		target = self.make_doc().name
		self.assertEqual(self.draft(ref_name=target).error_code, "invalid_arguments")
		self.assertEqual(self.draft(refs=[{"ref_name": target}]).error_code, "invalid_arguments")

	def test_dynamic_link_of_an_existing_document_cannot_be_changed(self):
		doc = self.make_doc(NOTE, ref_type=self.parent)
		args = {"doctype": NOTE, "name": doc.name, "changes": {"ref_name": self.make_doc().name}}
		self.assertEqual(self.call("update_document", args).error_code, "field_not_available")
