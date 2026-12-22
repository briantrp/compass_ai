from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai.guardrails import RedactionOptions, redact
from compass_ai.guardrails.stream import redact_events
from compass_ai.tests.unit.test_guardrails import ASSIGNMENTS, IDENTIFIERS, SECRETS
from compass_ai.types import StreamEvent

OPTIONS = RedactionOptions()


def pieces(text: str, size: int) -> list[StreamEvent]:
	return [StreamEvent("text", text=text[i : i + size]) for i in range(0, len(text), size)]


def joined(events, kind: str = "text") -> str:
	return "".join(e.text for e in events if e.kind == kind)


class TestStreamRedaction(UnitTestCase):
	def test_split_at_every_size_equals_redacting_the_whole(self):
		samples = [*SECRETS.values(), *ASSIGNMENTS, *IDENTIFIERS]
		for sample in samples:
			text = f"Here it is: {sample} and more words follow."
			expected = redact(text).text
			for size in (1, 2, 3, 7, 16):
				with self.subTest(sample=sample, size=size):
					out = list(redact_events(pieces(text, size), OPTIONS))
					self.assertEqual(joined(out), expected)

	def test_no_part_of_a_secret_is_ever_released(self):
		secret = SECRETS["anthropic"]
		released = ""
		for event in redact_events(pieces(f"Key {secret} end", 1), OPTIONS):
			released += event.text
			self.assertNotIn(secret[:8], released)

	def test_plain_text_is_not_held_until_the_end(self):
		out = list(redact_events(pieces("The invoice is overdue since last week. " * 3, 4), OPTIONS))
		self.assertGreater(len(out), 10)

	def test_reasoning_other_events_and_found(self):
		found: set[str] = set()
		events = [
			StreamEvent("reasoning", text="see CH9300762011"),
			StreamEvent("reasoning", text="623852957"),
			StreamEvent("text", text="done"),
			StreamEvent("finish", finish_reason="stop"),
			StreamEvent("usage", tokens_in=1, tokens_out=2),
		]
		out = list(redact_events(events, OPTIONS, found))
		self.assertEqual(joined(out, "reasoning"), "see [redacted: IBAN]")
		self.assertEqual([e.kind for e in out[-2:]], ["finish", "usage"])
		self.assertEqual(found, {"IBAN"})

	def test_an_interrupted_stream_drops_the_held_end(self):
		def source():
			yield StreamEvent("text", text="Key " + SECRETS["github"][:20])
			raise RuntimeError("stop")

		seen: list[StreamEvent] = []
		with self.assertRaises(RuntimeError):
			seen.extend(redact_events(source(), OPTIONS))
		self.assertNotIn("ghp_", joined(seen))
