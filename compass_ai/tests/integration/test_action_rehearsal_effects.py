"""Rehearsing a draft happens before anyone approved: it must leave nothing behind."""

from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.desk.doctype.todo.todo import ToDo
from frappe.model.document import Document

from compass_ai.actions import rehearsal
from compass_ai.tests.action_case import OWNER, PRIV, ActionCase
from compass_ai.tests.factories import _ensure_doctype
from compass_ai.tests.helpers import as_user

FETCH, LINE, LINES = "Actiontest Fetch", "Actiontest Line", "Actiontest Lines"


def _queue_everything(doc) -> None:
	frappe.enqueue("frappe.ping", enqueue_after_commit=True)
	frappe.db.after_commit.add(lambda: None)
	frappe.publish_realtime("rehearsal", {}, user="Administrator", after_commit=True)


def _queue_and_refuse(doc) -> None:
	_queue_everything(doc)
	frappe.throw("no")


def _queued() -> tuple[int, int, int]:
	log = getattr(frappe.local, "_realtime_log", [])
	return len(frappe.db.before_commit), len(frappe.db.after_commit), len(log)


class TestRehearsalLeavesNothing(ActionCase):
	def check(self) -> None:
		rehearsal.check_draft(frappe.get_doc({"doctype": "ToDo", "description": "x"}), "Administrator")

	def test_jobs_callbacks_and_events_are_dropped(self):
		before = _queued()
		with patch.object(ToDo, "validate", autospec=True, side_effect=_queue_everything):
			self.check()
		self.assertEqual(_queued(), before)

	def test_they_are_also_dropped_when_the_draft_is_refused(self):
		before = _queued()
		with patch.object(ToDo, "validate", autospec=True, side_effect=_queue_and_refuse):
			with self.assertRaises(rehearsal.Refused):
				self.check()
		self.assertEqual(_queued(), before)

	def test_commit_and_rollback_of_a_controller_do_nothing(self):
		def end_transaction(doc):
			frappe.db.commit()
			frappe.db.rollback()

		with patch.object(ToDo, "validate", autospec=True, side_effect=end_transaction):
			self.check()
		self.assertEqual(frappe.db._disable_transaction_control, 0)

	def test_only_the_controller_runs_and_mail_is_muted(self):
		muted = []
		with (
			patch.object(ToDo, "validate", autospec=True) as validate,
			patch.object(Document, "run_notifications", autospec=True) as notifications,
		):
			validate.side_effect = lambda doc: muted.append(frappe.flags.mute_emails)
			self.check()
		validate.assert_called_once()
		notifications.assert_not_called()
		self.assertEqual(muted, [True])
		self.assertFalse(frappe.flags.mute_emails)

	def test_unexpected_error_is_logged_without_its_message(self):
		with (
			patch.object(ToDo, "validate", autospec=True, side_effect=KeyError("secret-4711")),
			patch.object(frappe.logger("compass_ai"), "warning", autospec=True) as warning,
		):
			self.check()
		warning.assert_called_once()
		self.assertNotIn("4711", str(warning.call_args))
		self.assertNotIn("exc_info", warning.call_args.kwargs)


class TestRehearsalAgreesWithSaving(ActionCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		can = [{"role": cls.base, "read": 1, "write": 1, "create": 1}]
		who = {"fieldname": "who", "fieldtype": "Data", "label": "Who", "reqd": 1}
		source = {
			"fieldname": "source",
			"fieldtype": "Link",
			"label": "Source",
			"options": cls.names["target"],
		}
		_ensure_doctype(FETCH, [source, {**who, "fetch_from": "source.title"}], permissions=can)
		item = {"fieldname": "item", "fieldtype": "Data", "label": "Item", "reqd": 1}
		qty = {"fieldname": "qty", "fieldtype": "Int", "label": "Qty"}
		_ensure_doctype(LINE, [item, qty], istable=1)
		lines = {"fieldname": "lines", "fieldtype": "Table", "label": "Lines", "options": LINE, "reqd": 1}
		title = {"fieldname": "title", "fieldtype": "Data", "label": "Title"}
		_ensure_doctype(LINES, [title, lines], permissions=can)
		frappe.db.commit()

	def draft(self, doctype: str, user: str = OWNER, **values):
		return self.call("create_draft", {"doctype": doctype, "values": values}, user)

	def test_required_field_filled_by_fetch_from_does_not_block(self):
		target = self.make_doc(self.names["target"], title="Fetched")
		result = self.draft(FETCH, PRIV, source=target.name)
		self.assertTrue(result.ok, result.data)

	def test_missing_table_is_named(self):
		result = self.draft(LINES, title="N")
		self.assertIn("lines", result.data)

	def test_missing_column_of_a_row_is_named(self):
		result = self.draft(LINES, title="N", lines=[{"qty": 2}])
		self.assertIn("lines.item", result.data)


class TestDynamicLinkType(ActionCase):
	def test_type_of_a_filled_reference_cannot_change_alone(self):
		with as_user(OWNER):
			first = frappe.get_doc({"doctype": "ToDo", "description": "first"}).insert()
			second = frappe.get_doc(
				{
					"doctype": "ToDo",
					"description": "second",
					"reference_type": "ToDo",
					"reference_name": first.name,
				}
			).insert()
		args = {"doctype": "ToDo", "name": second.name, "changes": {"reference_type": "Note"}}
		result = self.call("update_document", args)
		self.assertEqual(result.error_code, "field_not_available", result.data)
