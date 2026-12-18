from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.constants import MAX_TOOL_CALLS_PER_TURN
from compass_ai.tests.example_app import P
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context
from compass_ai.types import ToolSpec

OPEN = {"type": "object", "properties": {"q": {"type": "string"}}, "additionalProperties": False}


def spec(name: str, handler: str = "echo", read_only: bool = True, schema: dict | None = None) -> ToolSpec:
	return ToolSpec(name, "d", schema or OPEN, P + handler, read_only, "compass", "compass")


class RegistryCase(IntegrationTestCase):
	def setUp(self):
		frappe.db.rollback()
		self.ctx = new_tool_context(frappe.session.user, "c", "m", frozenset())
		self._saved = (registry.catalog, registry.run_policies, registry.overrides)
		self.specs: dict[str, ToolSpec] = {}
		registry.catalog = lambda: self.specs
		registry.overrides = lambda: {}
		registry.run_policies = lambda *a: "allow"

	def tearDown(self):
		registry.catalog, registry.run_policies, registry.overrides = self._saved

	def add(self, s: ToolSpec) -> ToolSpec:
		self.specs[s.name] = s
		return s


class TestRegistry(RegistryCase):
	def test_unknown_disabled_and_writing_tools(self):
		self.assertEqual(registry.call("nope", "", self.ctx).error_code, "unknown_tool")
		hook = self.add(ToolSpec("x_tool", "d", {}, P + "echo", True, "hook", "x"))
		self.assertEqual(registry.call(hook.name, "", self.ctx).error_code, "tool_disabled")
		registry.overrides = lambda: {hook.key: True}
		self.assertTrue(registry.call(hook.name, "", self.ctx).ok)
		w = self.add(spec("writer", read_only=False))
		self.assertEqual(registry.call(w.name, "", self.ctx).error_code, "unsupported")

	def test_invalid_arguments_name_only_the_field(self):
		s = self.add(spec("echo_tool"))
		r = registry.call(s.name, '{"evil": 1}', self.ctx)
		self.assertEqual(r.error_code, "invalid_arguments")
		self.assertEqual(r.data, "The arguments are invalid: arguments.")

	def test_policy_deny_ask_and_garbage(self):
		s = self.add(spec("echo_tool"))
		for verdict in ("deny", "ask", "garbage"):
			registry.run_policies = lambda *a, v=verdict: v
			self.assertEqual(registry.call(s.name, "", self.ctx).error_code, "policy_denied")

	def test_call_limit_after_twelve(self):
		s = self.add(spec("echo_tool"))
		codes = [registry.call(s.name, "", self.ctx).error_code for _ in range(MAX_TOOL_CALLS_PER_TURN + 1)]
		self.assertEqual(codes[:-1], [""] * MAX_TOOL_CALLS_PER_TURN)
		self.assertEqual(codes[-1], "tool_limit")

	def test_handler_exception_text_never_reaches_the_result(self):
		s = self.add(spec("echo_tool", handler="tools_raises"))
		r = registry.call(s.name, "", self.ctx)
		self.assertEqual(r.error_code, "tool_failed")
		self.assertNotIn("SECRET", str(r))

	def test_default_enabled_rules(self):
		self.assertTrue(registry.default_enabled(spec("a_b")))
		self.assertFalse(registry.default_enabled(ToolSpec("x_y", "d", {}, "h", True, "hook", "x")))
		self.assertTrue(
			registry.default_enabled(ToolSpec("s", "d", {}, "h", True, "hook", "manual", "skill"))
		)

	def test_offered_hides_rag_tool_without_rag(self):
		self.add(spec(registry.RAG_TOOL_NAME))
		self.add(spec("other_tool"))
		self.assertEqual([s.name for s in registry.offered(False)], ["other_tool"])
		self.assertEqual(len(registry.offered(True)), 2)
		self.assertEqual(registry.tool_schemas(registry.offered(False))[0]["type"], "function")

	def test_validate_overrides_refuses_writing_tool(self):
		w = self.add(spec("writer", read_only=False))
		with self.assertRaises(frappe.ValidationError):
			registry.validate_overrides([(w.key, True)])
		registry.validate_overrides([(w.key, False), ("tool:unknown:thing", True)])
