"""The hook page and the source name the same hooks (T-US-20-1)."""

from __future__ import annotations

import re
from pathlib import Path

from frappe.tests import UnitTestCase

HOOKS = (
	"compass_tools",
	"compass_tool_policies",
	"compass_knowledge_sources",
	"compass_skills",
	"compass_prompt_contributions",
	"compass_audit_sinks",
	"compass_action_decided",
)
ROOT = Path(__file__).resolve().parents[3]
DOC = ROOT / "docs" / "architecture" / "extension-hooks.md"
PACKAGE = ROOT / "compass_ai"


def _source() -> str:
	# the readers live in several modules (extensions, audit, skills loader); tests are excluded
	files = (p for p in PACKAGE.rglob("*.py") if "tests" not in p.parts)
	return "\n".join(p.read_text(encoding="utf-8") for p in files)


class TestDocsHooks(UnitTestCase):
	def test_every_hook_has_a_section(self):
		text = DOC.read_text(encoding="utf-8")
		for hook in HOOKS:
			self.assertIn(f"\n## {hook}\n", text)

	def test_no_section_without_a_hook(self):
		text = DOC.read_text(encoding="utf-8")
		found = set(re.findall(r"^## (compass_\w+)$", text, re.M))
		self.assertEqual(found, set(HOOKS))

	def test_every_hook_is_read_in_source(self):
		# compass_skills fails until the skills reader exists (blocked by P21)
		source = _source()
		for hook in HOOKS:
			self.assertIn(hook, source, hook)
