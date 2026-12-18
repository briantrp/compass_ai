from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai.tools.context import MAX_SOURCES, SourceRegistry, new_tool_context


class TestToolContext(UnitTestCase):
	def test_numbers_start_at_one_and_same_document_keeps_number(self):
		reg = SourceRegistry()
		a = reg.add("ToDo", "1", "one")
		b = reg.add("ToDo", "2", "two")
		self.assertEqual((a.n, b.n), (1, 2))
		self.assertEqual(reg.add("ToDo", "1", "one").n, 1)
		self.assertEqual(len(reg.as_list()), 2)

	def test_thirteenth_source_is_refused(self):
		reg = SourceRegistry()
		for i in range(MAX_SOURCES):
			self.assertIsNotNone(reg.add("ToDo", str(i), "x"))
		self.assertIsNone(reg.add("ToDo", "extra", "x"))

	def test_call_counter_counts_up(self):
		reg = SourceRegistry()
		self.assertEqual([reg.next_call() for _ in range(3)], [1, 2, 3])

	def test_new_context_has_fresh_registry_and_request_id(self):
		a = new_tool_context("u", "c", "m", frozenset())
		b = new_tool_context("u", "c", "m", frozenset())
		self.assertNotEqual(a.request_id, b.request_id)
		self.assertIsNot(a.sources, b.sources)
