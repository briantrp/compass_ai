from __future__ import annotations

from unittest.mock import create_autospec, patch

from compass_ai.rag import retriever
from compass_ai.tests.tool_fixtures import USER_A, USER_B
from compass_ai.types import Chunk, Hit, RetrievalResult, SourceRef

from .test_tool_records import ToolCase, run


def hit(docname: str, text: str = "excerpt") -> Hit:
	chunk = Chunk("c", "frappe", "ToDo", docname, "description", "h", text)
	return Hit(chunk, 0.91, SourceRef("ToDo", docname, f"Label {docname}"))


class TestSearchKnowledge(ToolCase):
	def _run(self, user: str, result: RetrievalResult, args: dict | None = None):
		fake = create_autospec(retriever.retrieve, return_value=result)
		with patch("compass_ai.tools.knowledge.retrieve", fake):
			out, ctx = run(user, "search_knowledge", args or {"query": "q"})
		return out, ctx, fake

	def test_numbers_no_score_and_k_default(self):
		out, ctx, fake = self._run(USER_A, RetrievalResult((hit("a"), hit("b")), "ok"))
		self.assertEqual([h["n"] for h in out.data["hits"]], [1, 2])
		self.assertEqual(out.data["hits"][0]["text"], "excerpt")
		self.assertNotIn("score", str(out.data))
		self.assertEqual(set(out.data), {"hits", "state"})
		self.assertEqual(len(ctx.sources.as_list()), 2)
		self.assertEqual(fake.call_args.args[2], 6)

	def test_k_over_maximum_is_rejected_by_schema(self):
		out, _, fake = self._run(USER_A, RetrievalResult((), "ok"), {"query": "q", "k": 50})
		self.assertEqual(out.error_code, "invalid_arguments")
		fake.assert_not_called()

	def test_state_not_ok_gives_empty_hits_with_reason(self):
		out, ctx, _ = self._run(USER_A, RetrievalResult((hit("a"),), "off_no_vector"))
		self.assertEqual(out.data, {"hits": [], "state": "off_no_vector"})
		self.assertEqual(ctx.sources.as_list(), ())

	def test_retriever_called_as_ctx_user(self):
		for user in (USER_A, USER_B):
			_, _, fake = self._run(user, RetrievalResult((), "ok"), {"query": "q", "doctype": "ToDo", "k": 2})
			self.assertEqual(fake.call_args.args[:2], ("q", user))
			self.assertEqual(fake.call_args.args[2:], (2, "ToDo"))
