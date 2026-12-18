from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.tools.builtin import BUILTIN_TOOLS
from compass_ai.tools.schema import ToolArgError, parse_arguments

NAMES = {
	"search_records",
	"get_record",
	"count_records",
	"read_comments",
	"search_knowledge",
	"list_doctypes",
	"describe_doctype",
	"aggregate_records",
	"get_linked_documents",
	"get_activity",
	"get_my_work",
	"list_reports",
	"run_report",
}


class TestBuiltinContract(IntegrationTestCase):
	def test_unique_read_only_specs(self):
		names = [s.name for s in BUILTIN_TOOLS]
		# other PRs (P21 load_skill) append to the tuple, so only require our own
		self.assertTrue(NAMES <= set(names))
		self.assertEqual(len(names), len(set(names)))
		for s in BUILTIN_TOOLS:
			self.assertTrue(s.read_only)
			self.assertEqual((s.origin, s.app, s.kind), ("compass", "compass", "tool"))

	def test_schema_is_valid_and_closed(self):
		for s in BUILTIN_TOOLS:
			p = s.parameters
			self.assertEqual(p["type"], "object")
			self.assertFalse(p["additionalProperties"])
			self.assertTrue(set(p["required"]) <= set(p["properties"]))
			with self.assertRaises(ToolArgError):
				parse_arguments('{"evil": 1}', p)

	def test_handlers_resolve_and_are_callable(self):
		for s in BUILTIN_TOOLS:
			self.assertTrue(callable(frappe.get_attr(s.handler)), s.name)

	def test_limits_use_constants(self):
		by = {s.name: s.parameters["properties"] for s in BUILTIN_TOOLS}
		self.assertEqual(by["search_records"]["limit"]["maximum"], 20)
		self.assertEqual(by["search_knowledge"]["k"]["maximum"], 10)
		self.assertEqual(by["aggregate_records"]["limit"]["maximum"], 50)
		self.assertEqual(by["run_report"]["limit"]["maximum"], 50)

	def test_new_tools_are_on_by_default_and_listed(self):
		from compass_ai.tools import registry

		registry.clear_catalog_cache()
		offered = {s.name for s in registry.offered(rag_on=True)}
		self.assertTrue(NAMES <= offered)
