from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai.tools.records import (
	FieldNotAvailable,
	build_filters,
	order_clause,
)
from compass_ai.tools.schema import ToolArgError

READABLE = frozenset({"title", "status", "party"})


class TestBuildFilters(UnitTestCase):
	def test_scalar_and_operator_forms(self):
		out = build_filters({"title": "x", "status": ["IN", ["a", "b"]], "party": ["like", "%p%"]}, READABLE)
		self.assertEqual(out[0], ["title", "=", "x"])
		self.assertEqual(out[1], ["status", "in", ["a", "b"]])
		self.assertEqual(out[2], ["party", "like", "%p%"])

	def test_standard_fields_allowed(self):
		self.assertEqual(build_filters({"name": "x"}, READABLE), [["name", "=", "x"]])

	def test_hostile_field_names_look_like_unknown_fields(self):
		for name in ("owner.name", "title; drop", "title`", "Title", "1x", "secret", "token", "x" * 200):
			with self.assertRaises(FieldNotAvailable, msg=name):
				build_filters({name: "x"}, READABLE)

	def test_operator_outside_list(self):
		for op in ("=; select 1", "regexp", "union", ""):
			with self.assertRaises(ToolArgError):
				build_filters({"title": [op, "x"]}, READABLE)

	def test_too_many_filters(self):
		many = {f"f{i}": 1 for i in range(9)}
		with self.assertRaises(ToolArgError):
			build_filters(many, frozenset(many))

	def test_long_value_and_bad_shapes(self):
		for bad in (
			"x" * 201,
			{"a": 1},
			["in", "notalist"],
			["in", list(range(21))],
			["between", [1]],
			[1, 2],
			[],
		):
			with self.assertRaises(ToolArgError, msg=str(bad)[:30]):
				build_filters({"title": bad}, READABLE)

	def test_not_a_dict(self):
		with self.assertRaises(ToolArgError):
			build_filters(["title"], READABLE)  # type: ignore[arg-type]


class TestOrderClause(UnitTestCase):
	def test_default_and_direction(self):
		self.assertEqual(order_clause(None, None, READABLE), "modified desc")
		self.assertEqual(order_clause("title", "asc", READABLE), "title asc")
		self.assertEqual(order_clause("title", "x; drop", READABLE), "title desc")

	def test_sql_in_sort_by(self):
		for bad in ("title; drop table x", "title desc, (select 1)", "secret"):
			with self.assertRaises(FieldNotAvailable):
				order_clause(bad, "asc", READABLE)
