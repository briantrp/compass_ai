"""Redaction of a streamed answer: the end of the text is held back as long as a secret could still be
growing there, so a value that arrives in pieces is seen as a whole."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator

from compass_ai.guardrails import patterns, phrases, tables
from compass_ai.guardrails.checks import IBAN_LENGTHS
from compass_ai.guardrails.redact import find, read_iban, redact
from compass_ai.types import RedactionOptions, StreamEvent

# words that can be followed by, or be part of, a secret
_KEYWORD = re.compile(r"(?i)passw|passe|kennwort|pwd|secret|token|key|bearer|authorization|[:=|]\**$|^---")
_MAX_CONTEXT_WORDS = 16  # an IBAN in groups of four has at most 9
# released text kept to read the next piece: "das Passwort für den Server ist" must still be there
_TAIL = 200
_OPEN_QUOTES = (patterns.OPEN_QUOTE, phrases.OPEN_QUOTE, phrases.OPEN_PAIR)


def _risky(word: str) -> bool:
	return any(c.isdigit() for c in word) or word.isupper() or bool(_KEYWORD.search(word))


def _open_starts(text: str, options: RedactionOptions) -> Iterator[int]:
	"""Where something starts that is not complete yet."""
	heads = list(patterns.KEY_HEAD.finditer(text))
	if heads and not patterns.KEY_END.search(text, heads[-1].end()):
		yield heads[-1].start()
	for pattern in _OPEN_QUOTES:
		if quoted := pattern.search(text):
			yield quoted.start()
	if options.ibans:
		# lower case groups without digits ("nwbk") would otherwise look like plain words
		for head in patterns.IBAN_HEAD.finditer(text, max(0, len(text) - 60)):
			compact, pos = read_iban(text, head)
			if pos >= len(text) and len(compact) < IBAN_LENGTHS.get(compact[:2], 0):
				yield head.start()


def safe_length(text: str, options: RedactionOptions, start: int = 0) -> int:
	"""Up to where `text` can be released: no secret that is still incomplete starts before this point.

	Text before `start` is already released and only read as context."""
	words = [m.span() for m in re.finditer(r"\S+", text[start:])]
	cut = len(text) - start
	if words and words[-1][1] == cut:
		cut = words.pop()[0]  # the last word may still grow
	for begin, end in reversed(words[-_MAX_CONTEXT_WORDS:]):
		if not _risky(text[start + begin : start + end]):
			break
		cut = begin
	cut += start
	if cut <= start:
		return start  # nothing to release: do not scan a long unbroken word again for every piece
	if (row := tables.open_row(text)) is not None:
		cut = min(cut, row)  # its cells are only known when the row is complete
		if cut <= start:
			return start
	cut = max(start, min([cut, *_open_starts(text, options)]))
	if cut == start:
		return start
	# a finding must not be cut in two
	for begin, end, _kind in reversed(find(text, options)):
		if begin < cut < end:
			cut = max(start, begin)
	return cut


class _Buffer:
	def __init__(self, options: RedactionOptions, found: set[str]) -> None:
		self.options, self.found, self.pending, self.tail = options, found, "", ""

	def push(self, text: str, *, final: bool = False) -> str:
		self.pending += text
		whole, start = self.tail + self.pending, len(self.tail)
		cut = len(whole) if final else safe_length(whole, self.options, start)
		if cut == start:
			return ""  # everything is held back: the context stays as it is
		done = redact(whole[:cut], self.options, start)
		self.tail, self.pending = tables.context(whole[:cut], _TAIL), whole[cut:]
		self.found.update(done.kinds)
		return done.text


def redact_events(
	events: Iterable[StreamEvent], options: RedactionOptions, found: set[str] | None = None
) -> Iterator[StreamEvent]:
	"""`text` and `reasoning` come out redacted; other events pass through. `found` collects the kinds.

	If the source raises (stop, provider error) the held back end is dropped, never released unchecked."""
	found = set() if found is None else found
	buffers = {kind: _Buffer(options, found) for kind in ("reasoning", "text")}

	def drain() -> Iterator[StreamEvent]:
		for kind, buffer in buffers.items():
			if out := buffer.push("", final=True):
				yield StreamEvent(kind, text=out)

	for event in events:
		if event.kind in buffers:
			if out := buffers[event.kind].push(event.text):
				yield StreamEvent(event.kind, text=out)
			continue
		if event.kind == "finish":
			yield from drain()
		yield event
	yield from drain()
