from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai.types import ProviderConfig, ToolSpec


class TestTypes(UnitTestCase):
	def test_provider_config_repr_hides_api_key(self):
		config = ProviderConfig(
			name="p", base_url="https://x.example", model="m", slot="chat", api_key="SECRET-KEY"
		)
		self.assertNotIn("SECRET-KEY", repr(config))

	def test_tool_spec_key_joins_kind_app_and_name(self):
		spec = ToolSpec("n", "d", {}, "a.b", True, "hook", "myapp")
		self.assertEqual(spec.key, "tool:myapp:n")
