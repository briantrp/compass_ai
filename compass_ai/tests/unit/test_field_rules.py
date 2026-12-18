from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai.field_rules import (
	LINK_MASK,
	FieldMeta,
	FieldPath,
	clean_value,
	parse_field_path,
	select_indexable,
	select_readable,
)


def _f(name: str, fieldtype: str = "Data", **kw) -> FieldMeta:
	base = {
		"label": name,
		"options": "",
		"permlevel": 0,
		"hidden": False,
		"is_virtual": False,
		"masked": False,
	}
	return FieldMeta(name, fieldtype=fieldtype, **(base | kw))


class TestFieldRules(UnitTestCase):
	def test_forbidden_types_never_readable(self):
		for ftype in (
			"Password",
			"Code",
			"JSON",
			"Attach",
			"Signature",
			"Geolocation",
			"Barcode",
			"Color",
			"Icon",
		):
			f = _f("x", ftype)
			self.assertEqual(select_readable([f], {"x"}, set()), (), ftype)

	def test_readable_filters(self):
		fields = [
			_f("ok"),
			_f("nope"),
			_f("hid", hidden=True),
			_f("virt", is_virtual=True),
			_f("mask", masked=True),
			_f("blk"),
			_f("iban", options="IBAN"),
		]
		permitted = {"ok", "hid", "virt", "mask", "blk", "iban"}
		got = select_readable(fields, permitted, {"blk"})
		self.assertEqual([f.fieldname for f in got], ["ok"])

	def test_indexable_filters(self):
		fields = [
			_f("t", "Text"),
			_f("n", "Int"),
			_f("lvl", permlevel=1),
			_f("hid", hidden=True),
			_f("blk"),
			_f("m", masked=True),
			_f("bar", options="Barcode"),
		]
		got = select_indexable(fields, {"blk"})
		self.assertEqual([f.fieldname for f in got], ["t"])

	def test_clean_value(self):
		self.assertEqual(clean_value(None, "Data", 10), "")
		self.assertEqual(clean_value("", "Data", 10), "")
		self.assertEqual(clean_value("<p>Hallo   <b>Welt</b></p>", "Text Editor", None), "Hallo Welt")
		self.assertEqual(clean_value("abcdefghij", "Data", 5), "abcde...")
		self.assertEqual(clean_value(1, "Check", None), "1")
		self.assertEqual(clean_value(0, "Check", None), "0")
		self.assertEqual(clean_value(12, "Int", None), "12")

	def test_parse_field_path(self):
		self.assertEqual(parse_field_path("title"), FieldPath("field", fieldname="title"))
		self.assertEqual(
			parse_field_path("items.3.description"), FieldPath("child", "items", 3, "description")
		)
		self.assertEqual(parse_field_path("_comment:abc"), FieldPath("comment", fieldname="abc"))
		self.assertEqual(parse_field_path("_file:f1"), FieldPath("file", fieldname="f1"))

	def test_link_mask_constant(self):
		self.assertEqual(LINK_MASK, "(nicht zugänglich)")
