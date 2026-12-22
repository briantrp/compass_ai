"""Fields closed by the admin block list or by their permission level cannot be probed: not by keyword,
filter or sorting, and not through a table that holds them."""

from __future__ import annotations

from contextlib import ExitStack
from unittest.mock import patch

import frappe

from compass_ai import field_access
from compass_ai.tests.factories import CHILD, PARENT, make_test_doctypes
from compass_ai.tests.more_tools_case import ORDER, MoreToolsCase, run
from compass_ai.tests.perm_support import settings_override
from compass_ai.tests.tool_fixtures import ITEM, LINE, PARTY_ONE, USER_A, USER_B, make_item
from compass_ai.tests.tool_fixtures_more import make_order
from compass_ai.types import Chunk

SECRET = "sentinel-probe-note"
MARGIN = 987654


def blocked(*pairs: tuple[str, str]):
	return settings_override(field_blocks=[{"document_type": dt, "fieldname": fn} for dt, fn in pairs])


class ProbeCase(MoreToolsCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.order = make_order("Order probe", PARTY_ONE, 70, note=SECRET, margin=MARGIN)
		cls.item = make_item("Probe item", PARTY_ONE, lines=[{"text": SECRET}])
		frappe.db.commit()

	def search(self, user: str, doctype: str, text: str, indexed: dict[str, tuple[str, ...]]) -> list[str]:
		"""Keyword search with an index over `indexed` that always finds the probe document."""
		meta_class = type(frappe.get_meta(doctype))

		def search_fields(meta):
			names = indexed.get(meta.name, ())
			return [meta.get_field(n) or frappe._dict(fieldname=n, fieldtype="Data") for n in names]

		hit = [{"name": self.order if doctype == ORDER else self.item}]
		with ExitStack() as stack:
			stack.enter_context(
				patch.object(meta_class, "get_global_search_fields", autospec=True, side_effect=search_fields)
			)
			index = stack.enter_context(
				patch("compass_ai.tools.keyword.global_search", autospec=True, return_value=hit)
			)
			result = run(user, "search_records", {"doctype": doctype, "text": text})
		self.assertTrue(result.ok, result)
		self.index_used = index.called
		return [r["name"] for r in result.data["rows"]]


class TestKeywordProbe(ProbeCase):
	def test_blocked_field(self):
		fields = {ORDER: ("title", "note")}
		self.assertEqual(self.search(USER_A, ORDER, SECRET, fields), [self.order])
		with blocked((ORDER, "note")):
			self.assertEqual(self.search(USER_A, ORDER, SECRET, fields), [])
			self.assertEqual(self.search(USER_A, ORDER, "Order probe", fields), [self.order])

	def test_field_above_the_permission_level(self):
		fields = {ORDER: ("title", "margin")}
		self.assertEqual(self.search(USER_A, ORDER, str(MARGIN), fields), [self.order])
		self.assertEqual(self.search(USER_B, ORDER, str(MARGIN), fields), [])
		self.assertEqual(self.search(USER_B, ORDER, "Order probe", fields), [self.order])

	def test_blocked_child_field_and_blocked_table(self):
		fields = {ITEM: ("title",), LINE: ("text",)}
		self.assertEqual(self.search(USER_A, ITEM, SECRET, fields), [self.item])
		for pair in ((LINE, "text"), (ITEM, "lines")):
			with self.subTest(pair=pair), blocked(pair):
				self.assertEqual(self.search(USER_A, ITEM, SECRET, fields), [])

	def test_index_is_used_when_every_indexed_field_is_readable(self):
		self.search(USER_B, ORDER, "Order probe", {ORDER: ("name", "title", "note")})
		self.assertTrue(self.index_used)


class TestFilterProbe(ProbeCase):
	def refused(self, user: str, field: str, value: object) -> None:
		for tool, args in (
			("search_records", {"filters": {field: value}}),
			("search_records", {"sort_by": field}),
			("count_records", {"filters": {field: value}}),
			("aggregate_records", {"filters": {field: value}}),
			("aggregate_records", {"group_by": field}),
		):
			result = run(user, tool, {"doctype": ORDER, **args})
			self.assertEqual(result.error_code, "field_not_available", (tool, args))

	def test_blocked_field(self):
		with blocked((ORDER, "note")):
			self.refused(USER_A, "note", SECRET)

	def test_field_above_the_permission_level(self):
		self.refused(USER_B, "margin", MARGIN)


class TestDerivedValues(ProbeCase):
	def test_blocked_currency_gives_no_symbol(self):
		args = {"doctype": ORDER, "name": self.order}
		self.assertIn("Fr", run(USER_A, "get_record", args).data["fields"]["amount"])
		frappe.local.field_currency = None  # Frappe keeps the currency per document for one request
		with blocked((ORDER, "currency")):
			self.assertNotIn("Fr", run(USER_A, "get_record", args).data["fields"]["amount"])


class TestIndexedTable(ProbeCase):
	"""A closed table closes its rows, also where only the child fields are looked at."""

	def setUp(self):
		super().setUp()
		make_test_doctypes()
		self.doc = frappe.get_doc({"doctype": PARENT, "title": "t", "items": [{"description": SECRET}]})
		self.chunk = Chunk("c1", "frappe", PARENT, "d", "items.1.description", "h", SECRET)

	def reaches_index(self) -> tuple[bool, bool]:
		texts = [text for _path, text in field_access.indexable_texts(self.doc)]
		still = field_access.chunk_still_allowed(self.chunk, field_access.blocks(), frozenset({"frappe"}))
		return SECRET in texts, still

	def test_blocked_table(self):
		self.assertEqual(self.reaches_index(), (True, True))
		with blocked((PARENT, "items")):
			self.assertEqual(self.reaches_index(), (False, False))
		with blocked((CHILD, "description")):
			self.assertEqual(self.reaches_index(), (False, False))

	def test_table_above_level_zero_or_hidden(self):
		def restore():
			frappe.db.rollback()
			frappe.clear_cache(doctype=PARENT)

		self.addCleanup(restore)
		for prop in ("permlevel", "hidden"):
			with self.subTest(prop=prop):
				frappe.db.set_value("DocField", {"parent": PARENT, "fieldname": "items"}, prop, 1)
				frappe.clear_cache(doctype=PARENT)
				self.assertEqual(self.reaches_index(), (False, False))
			restore()
