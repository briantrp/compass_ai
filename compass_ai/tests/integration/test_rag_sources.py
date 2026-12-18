from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai import extensions
from compass_ai.extensions import KnowledgeSource
from compass_ai.rag import sources


class TestRagSources(IntegrationTestCase):
	def setUp(self) -> None:
		sources.invalidate_indexed_doctypes()
		self.addCleanup(sources.invalidate_indexed_doctypes)

	def _with_hooks(self, entries):
		return patch("compass_ai.rag.sources.knowledge_sources", return_value=entries)

	def test_default_sources_exclude_special_doctypes_and_frappe(self):
		self.assertEqual(sources._default_doctypes("frappe"), ())
		found = sources._default_doctypes("erpnext")
		self.assertIn("Item", found)
		self.assertNotIn("Stock Settings", found)  # single
		self.assertNotIn("Sales Order Item", found)  # child table
		self.assertFalse([d for d in found if d.startswith(("Compass ", "Flow "))])
		for dt in found:
			flags = frappe.db.get_value("DocType", dt, ["is_virtual", "custom"], as_dict=1)
			self.assertEqual((flags.is_virtual, flags.custom), (0, 0))
		self.assertEqual(sources._default_doctypes("compass_ai"), ())  # own DocTypes are prefixed

	def test_hook_overrides_default_and_attachments_flag_works(self):
		with self._with_hooks([KnowledgeSource("erpnext", ("Item",), True)]):
			sources.invalidate_indexed_doctypes()
			self.assertEqual(sources.doctypes_of("erpnext"), ("Item",))
			self.assertEqual(sources.app_of("Item"), "erpnext")
			self.assertTrue(sources.attachments_enabled("erpnext"))
			self.assertFalse(sources.attachments_enabled("frappe"))

	def test_hook_entries_for_reserved_single_child_and_unknown_are_dropped(self):
		bad = ("Compass Message", "Stock Settings", "Sales Order Item", "Does Not Exist", "Item")
		with self._with_hooks([KnowledgeSource("erpnext", bad, False)]):
			sources.invalidate_indexed_doctypes()
			self.assertEqual(sources.doctypes_of("erpnext"), ("Item",))

	def test_broken_hook_and_wrong_type_are_skipped(self):
		good = lambda: {"doctypes": ["Item"], "attachments": True}  # noqa: E731
		fns = {
			"a.bad": lambda: 1 / 0,
			"a.wrong": lambda: ["Item"],
			"a.good": good,
			"a.badflag": lambda: {"doctypes": ["x"], "attachments": "y"},
		}
		entries = [("app1", "a.bad"), ("app2", "a.wrong"), ("app3", "a.badflag"), ("app4", "a.good")]
		with (
			patch("compass_ai.extensions.iter_hook_entries", return_value=entries),
			patch("compass_ai.extensions.frappe.get_attr", side_effect=lambda p: fns[p]),
			patch("compass_ai.extensions._log") as log,
		):
			result = extensions.knowledge_sources()
		self.assertEqual(result, [KnowledgeSource("app4", ("Item",), True)])
		self.assertEqual(log.call_count, 3)
