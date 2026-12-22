"""Pure checks of proposed and edited values."""

from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai.actions.values import BadValue, coerce_input, has_placeholder, normalize, stored


class TestActionValues(UnitTestCase):
	def test_typed_text_becomes_a_number(self):
		cases = (("3", "Int", 3), (" 4.5 ", "Currency", 4.5), ("true", "Check", 1), ("0", "Check", 0))
		for text, fieldtype, expected in cases:
			self.assertEqual(normalize(coerce_input(text, fieldtype), fieldtype), expected)

	def test_text_that_is_no_number_is_refused(self):
		for text, fieldtype in (("two", "Int"), ("2.5", "Int"), ("nan", "Float"), ("yes", "Check")):
			with self.assertRaises(BadValue):
				normalize(coerce_input(text, fieldtype), fieldtype)

	def test_model_arguments_stay_strict(self):
		with self.assertRaises(BadValue):
			normalize("3", "Int")

	def test_types(self):
		self.assertEqual(normalize("2026-01-31", "Date"), "2026-01-31")
		for value, fieldtype in (("31.01.2026", "Date"), ("c", "Select"), (1, "Data"), ("x", "Password")):
			with self.assertRaises(BadValue):
				normalize(value, fieldtype, "a\nb")

	def test_rich_text_is_escaped(self):
		self.assertEqual(stored("<a>\nb", "Text Editor"), "&lt;a&gt;<br>b")

	def test_placeholders_are_found_anywhere(self):
		self.assertTrue(has_placeholder({"changes": {"title": "x [Redacted: IBAN]"}}))
		self.assertFalse(has_placeholder({"changes": {"title": "redacted"}}))
