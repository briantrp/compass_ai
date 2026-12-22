"""The system prompt is short, ordered, and promises only tools that are offered."""

from __future__ import annotations

import re

from frappe.tests import UnitTestCase

from compass_ai.chat.prompt import assemble
from compass_ai.chat.prompt_text import CORE_PROMPT, tool_guide
from compass_ai.tools.builtin import BUILTIN_TOOLS

ALL = frozenset(s.name for s in BUILTIN_TOOLS)
KW = {"nonce": "n0nce000", "today": "2026-12-18", "tz": "Europe/Zurich", "lang": "de"}
WORD_BUDGET = 540


def mentioned(text: str) -> set[str]:
	return {n for n in ALL if re.search(rf"\b{n}\b", text)}


class TestToolGuide(UnitTestCase):
	def test_whole_prompt_is_compact(self):
		words = len((CORE_PROMPT + "\n" + tool_guide(ALL, True)).split())
		self.assertLessEqual(words, WORD_BUDGET)

	def test_order_of_work(self):
		guide = tool_guide(ALL, True)
		marks = ["open document", "skill list", "list_doctypes", "Fetch data", "search_knowledge", "3 rounds"]
		positions = [guide.index(m) for m in marks]
		self.assertEqual(positions, sorted(positions))
		numbers = re.findall(r"^(\d)\. ", guide, re.M)
		self.assertEqual(numbers, ["1", "2", "3", "4", "5"])

	def test_no_promise_of_tools_that_are_missing(self):
		for offered in (
			ALL,
			{"search_records"},
			{"get_record", "search_knowledge"},
			{"list_reports"},
			{"load_skill"},
		):
			guide = tool_guide(offered, True)
			self.assertLessEqual(mentioned(guide), set(offered), offered)
		self.assertEqual(mentioned(CORE_PROMPT), set())  # the fixed part names no tool at all

	def test_skill_step_needs_skills_and_the_tool(self):
		self.assertIn("load_skill", tool_guide(ALL, True))
		self.assertNotIn("load_skill", tool_guide(ALL, False))
		self.assertNotIn("load_skill", tool_guide({"search_records"}, True))

	def test_calculation_rule_follows_the_aggregate_tool(self):
		self.assertIn("aggregate_records", tool_guide(ALL, False))
		self.assertIn("Never add up", tool_guide(ALL, False))
		without = tool_guide({"search_records"}, False)
		self.assertNotIn("aggregate_records", without)
		self.assertIn("calculated", without)

	def test_charts_are_offered_only_with_tools_that_deliver_data(self):
		self.assertIn("`chart`", tool_guide(ALL, False))
		self.assertNotIn("`chart`", tool_guide({"list_doctypes"}, False))

	def test_evaluations_become_charts_and_record_lists_stay_tables(self):
		guide = tool_guide(ALL, False)
		self.assertIn("without being asked", guide)
		self.assertIn("open or edit", guide)
		self.assertIn("no chart", guide)

	def test_no_tools_no_guide(self):
		self.assertEqual(tool_guide(set(), True), "")

	def test_assemble_places_the_guide_in_the_first_message(self):
		out = assemble(
			"q", blocks=[], history=[], contributions=[], skill_lines=["- a: b"], offered_tools=ALL, **KW
		)
		first = out.messages[0].content
		self.assertTrue(first.startswith(CORE_PROMPT))
		self.assertIn("Order of work:", first)
		self.assertEqual(sum(m.role == "system" for m in out.messages), 3)

	def test_assemble_without_tools_has_no_guide(self):
		out = assemble(
			"q", blocks=[], history=[], contributions=[], skill_lines=[], tools_offered=False,
			offered_tools=ALL, **KW,
		)  # fmt: skip
		self.assertNotIn("Order of work:", out.messages[0].content)
		self.assertEqual(mentioned("\n".join(m.content for m in out.messages if m.role == "system")), set())
