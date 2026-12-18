from __future__ import annotations

from unittest.mock import patch

from frappe.tests import UnitTestCase

from compass_ai import extensions
from compass_ai.tests import example_app as ex


def hooks(overrides: dict | None = None):
	data = {**ex.HOOKS, **(overrides or {})}
	return patch.object(
		extensions.frappe,
		"get_hooks",
		lambda hook, app_name=None: data.get(hook, []) if app_name == ex.APP else [],
	)


def apps():
	return patch.object(extensions.frappe, "get_installed_apps", lambda: [ex.APP, "compass_ai"])


class TestHookTools(UnitTestCase):
	def test_broken_entries_are_skipped_and_good_ones_kept(self):
		with apps(), hooks():
			specs = extensions.load_hook_tools()
		self.assertEqual([s.name for s in specs], ["example_app_echo", "example_app_write"])
		self.assertEqual(specs[0].origin, "hook")
		self.assertFalse(specs[1].read_only)

	def test_non_string_hook_values_are_skipped(self):
		with apps(), hooks({"compass_tools": [1, None]}):
			self.assertEqual(extensions.load_hook_tools(), ())


class TestPolicies(UnitTestCase):
	def run_with(self, path: str):
		with apps(), hooks({"compass_tool_policies": [path]}):
			return extensions.run_policies("u", "t", {})

	def test_allow(self):
		self.assertEqual(self.run_with(ex.P + "echo_policy"), "allow")

	def test_error_is_deny(self):
		self.assertEqual(self.run_with(ex.P + "tools_raises"), "deny")

	def test_unknown_value_is_deny_and_ask_stays_ask(self):
		self.assertEqual(self.run_with(ex.P + "contribution"), "deny")
		with patch.object(extensions.frappe, "get_attr", lambda p: lambda u, t, a: "ask"):
			self.assertEqual(self.run_with("x.y"), "ask")

	def test_policy_gets_a_copy_in_the_registry_call(self):
		args = {"q": "a"}
		with apps(), hooks({"compass_tool_policies": [ex.P + "policy_allow"]}):
			extensions.run_policies("u", "t", args)
		# run_policies hands the dict over as given: the registry passes a deepcopy (see test_registry)
		self.assertIn("mutated", args)


class TestContributions(UnitTestCase):
	def test_cut_per_entry_and_total_and_errors_skip_only_the_entry(self):
		with apps(), hooks():
			out = extensions.prompt_contributions("u")
		self.assertEqual(out[0], "Use formal Swiss German.")
		self.assertEqual(len(out[1]), 2_000)
		self.assertLessEqual(sum(map(len, out)), extensions.CONTRIBUTIONS_TOTAL_MAX_CHARS)
