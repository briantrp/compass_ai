from __future__ import annotations

import dataclasses

import frappe

from compass_ai.constants import TOOL_RESULT_MAX_CHARS, TOOL_RESULT_MAX_ROWS
from compass_ai.tools import registry
from compass_ai.tools.bounds import bound_result
from compass_ai.types import ToolResult

from .test_registry import RegistryCase, spec


class TestBounds(RegistryCase):
	def test_rows_capped(self):
		r = bound_result(ToolResult(True, [{"i": i} for i in range(30)]))
		self.assertEqual((len(r.data), r.truncated), (TOOL_RESULT_MAX_ROWS, True))

	def test_chars_capped_from_longest_list(self):
		r = bound_result(ToolResult(True, {"rows": [{"t": "x" * 2_000} for _ in range(10)]}))
		self.assertTrue(r.truncated)
		self.assertLessEqual(len(frappe.as_json(r.data)), TOOL_RESULT_MAX_CHARS + 200)

	def test_long_string_cut_hard(self):
		r = bound_result(ToolResult(True, "y" * 20_000))
		self.assertEqual((len(r.data), r.truncated), (TOOL_RESULT_MAX_CHARS, True))

	def test_small_result_untouched(self):
		src = ToolResult(True, {"a": 1})
		self.assertIs(bound_result(src), src)


def bad_type(ctx, args):
	return {"ok": True, "data": 5}


def bad_keys(ctx, args):
	return {"ok": True, "extra": 1}


def writes(ctx, args):
	frappe.get_doc({"doctype": "ToDo", "description": "must not persist"}).insert()
	return {"ok": True}


class TestHandlerReturn(RegistryCase):
	def run_handler(self, fn):
		s = dataclasses.replace(spec(fn.__name__), handler=f"{__name__}.{fn.__name__}")
		self.add(s)
		return registry.call(s.name, "", self.ctx)

	def test_wrong_return_type_and_keys_fail_closed(self):
		self.assertEqual(self.run_handler(bad_type).error_code, "tool_failed")
		self.assertEqual(self.run_handler(bad_keys).error_code, "tool_failed")

	def test_write_in_handler_fails_and_stores_nothing(self):
		self.assertEqual(self.run_handler(writes).error_code, "tool_failed")
		frappe.db.rollback()
		self.assertFalse(frappe.db.exists("ToDo", {"description": "must not persist"}))
