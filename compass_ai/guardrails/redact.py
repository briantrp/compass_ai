"""Replace findings with a placeholder that names the kind, never the value."""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from compass_ai.guardrails import patterns, phrases, tables
from compass_ai.guardrails.checks import IBAN_LENGTHS, ahv_ok, card_ok, iban_ok
from compass_ai.types import ChatMessage, RedactionOptions

PLACEHOLDER_PREFIX = "[redacted: "
Span = tuple[int, int, str]
_IBAN_GAPS = " \u00a0\u202f-"

__all__ = [
	"PLACEHOLDER_PREFIX",
	"Redaction",
	"RedactionOptions",
	"find",
	"read_iban",
	"redact",
	"redact_data",
	"redact_messages",
]


@dataclass(frozen=True, slots=True)
class Redaction:
	text: str
	kinds: frozenset[str] = frozenset()


def _matches(pattern: re.Pattern[str], text: str, kind: str) -> Iterator[Span]:
	group = "v" if "v" in pattern.groupindex else 0
	for match in pattern.finditer(text):
		yield match.start(group), match.end(group), kind


def _secrets(text: str) -> Iterator[Span]:
	yield from _matches(patterns.KEY_BLOCK, text, patterns.PRIVATE_KEY)
	for pattern in (
		patterns.VENDOR_TOKEN,
		patterns.BEARER,
		patterns.AUTH_HEADER,
		patterns.WEBHOOK_URL,
		patterns.SESSION_ID,
	):
		yield from _matches(pattern, text, patterns.API_KEY)
	for pattern in (patterns.URL_PASSWORD, *patterns.ASSIGNMENTS, phrases.PROSE, phrases.QUOTED):
		yield from _matches(pattern, text, patterns.PASSWORD)
	yield from _pairs(text)
	for start, end in tables.find_values(text):
		yield start, end, patterns.PASSWORD


def _pairs(text: str) -> Iterator[Span]:
	"""Every value after the first one in "Passwort: admin / x / y"."""
	if not phrases.HAS_PAIR.search(text) or not phrases.HAS_WORD.search(text):
		return
	for head, following in phrases.PAIRS:
		for match in head.finditer(text):
			pos = match.end()
			while value := following.match(text, pos):
				yield *value.span("qv" if value["qv"] else "v"), patterns.PASSWORD
				pos = value.end()


def _digits(match: re.Match[str]) -> str:
	return re.sub(r"\D", "", match.group())


def _numbers(text: str, options: RedactionOptions) -> Iterator[Span]:
	for match in patterns.AHV_NUMBER.finditer(text):
		if ahv_ok(_digits(match)):
			yield match.start(), match.end(), patterns.AHV
	if options.cards:
		for match in patterns.CARD_NUMBER.finditer(text):
			if card_ok(_digits(match)):
				yield match.start(), match.end(), patterns.CARD
	if options.ibans:
		yield from _ibans(text)


def read_iban(text: str, head: re.Match[str]) -> tuple[str, int]:
	"""The compact IBAN after `head`, at most as long as its country uses, and where reading stopped."""
	size = IBAN_LENGTHS.get(head.group()[:2].upper(), 0)
	compact, pos = head.group().upper(), head.end()
	while len(compact) < size and pos < len(text):
		char = text[pos]
		if char.isascii() and char.isalnum():
			compact += char.upper()
		elif not (char in _IBAN_GAPS and text[pos - 1] not in _IBAN_GAPS):
			break
		pos += 1
	return compact, pos


def _ibans(text: str) -> Iterator[Span]:
	"""Read exactly as many characters as the country uses, so a following word is never swallowed."""
	for head in patterns.IBAN_HEAD.finditer(text):
		compact, pos = read_iban(text, head)
		if (pos >= len(text) or not text[pos].isalnum()) and iban_ok(compact):
			yield head.start(), pos, patterns.IBAN


def find(text: str, options: RedactionOptions) -> list[Span]:
	"""Sorted, non overlapping spans to replace. Overlaps are joined, the earlier kind names them."""
	spans: list[Span] = []
	for start, end, kind in sorted([*_secrets(text), *_numbers(text, options)]):
		if spans and start < spans[-1][1]:
			spans[-1] = (spans[-1][0], max(end, spans[-1][1]), spans[-1][2])
		else:
			spans.append((start, end, kind))
	return spans


def redact(text: str, options: RedactionOptions | None = None, start: int = 0) -> Redaction:
	"""`start`: text before it is only context (already released by a stream) and is not returned."""
	spans = [
		(max(begin, start), end, kind)
		for begin, end, kind in find(text, options or RedactionOptions())
		if end > start
	]
	if not spans:
		return Redaction(text[start:])
	parts, last = [], start
	for begin, end, kind in spans:
		parts += [text[last:begin], f"{PLACEHOLDER_PREFIX}{kind}]"]
		last = end
	parts.append(text[last:])
	return Redaction("".join(parts), frozenset(kind for _start, _end, kind in spans))


def redact_data(value: object, options: RedactionOptions | None = None) -> object:
	"""Every string inside dicts and lists, for tool schemas and tool results (before they are cut)."""
	if isinstance(value, str):
		return redact(value, options).text
	if isinstance(value, list | tuple):
		return [redact_data(item, options) for item in value]
	if isinstance(value, dict):
		return {key: _redact_entry(key, item, options) for key, item in value.items()}
	return value


def _redact_entry(key: object, item: object, options: RedactionOptions | None) -> object:
	"""`{"password": "x"}` is an assignment too, although key and value are separate strings."""
	if isinstance(item, str) and isinstance(key, str):
		line = f"{key}: {item}"
		done = redact(line, options)
		if done.kinds and done.text.startswith(f"{key}: "):
			return done.text[len(key) + 2 :]
	return redact_data(item, options)


def redact_messages(
	messages: Sequence[ChatMessage], options: RedactionOptions | None = None
) -> tuple[list[ChatMessage], frozenset[str]]:
	"""Content and tool call arguments of every message, plus the kinds found."""
	kinds: set[str] = set()

	def clean(text: str) -> str:
		done = redact(text, options)
		kinds.update(done.kinds)
		return done.text

	out = [
		dataclasses.replace(
			m,
			content=clean(m.content),
			tool_calls=tuple(dataclasses.replace(c, arguments=clean(c.arguments)) for c in m.tool_calls),
		)
		for m in messages
	]
	return out, frozenset(kinds)
