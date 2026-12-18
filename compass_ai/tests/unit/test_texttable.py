from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai.tools import texttable


class TestTextTable(UnitTestCase):
	def test_separator_and_breaks_cannot_forge_a_row(self):
		text, shown = texttable.render(["a", "b"], [["x | y\nz", 1]], 50)
		self.assertEqual(shown, 1)
		self.assertEqual(len(text.splitlines()), 2)
		self.assertEqual(text.splitlines()[1], "x / y z | 1")

	def test_budget_drops_whole_rows(self):
		rows = [[f"row {i}"] for i in range(100)]
		text, shown = texttable.render(["h"], rows, 50, budget=60)
		self.assertLess(shown, 100)
		self.assertLessEqual(len(text), 60)
		self.assertEqual(len(text.splitlines()), shown + 1)

	def test_cell_is_cut(self):
		text, _ = texttable.render(["h"], [["x" * 500]], 20)
		self.assertEqual(text.splitlines()[1], "x" * 20)
