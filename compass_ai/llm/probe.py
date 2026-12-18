"""Connection probe for the admin test button. Pure: no Frappe, no I/O besides the client it is given."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from compass_ai.exceptions import (
	EgressBlocked,
	ProviderAuthError,
	ProviderBadResponse,
	ProviderError,
	ProviderTimeout,
	ProviderUnreachable,
)
from compass_ai.types import ChatMessage, ChatOptions, Slot

PROBE_TEXT = "ping"  # fixed text: no user data ever leaves with a test
PROBE_MAX_TOKENS = 8
# closed set of kinds the UI knows (API-10)
ERROR_KINDS = frozenset({"http_4xx", "http_5xx", "bad_response", "too_large"})


@dataclass(frozen=True, slots=True)
class ProbeResult:
	ok: bool
	error_kind: str | None
	latency_ms: int
	dimension: int | None


def classify(exc: ProviderError) -> str:
	"""Map a typed provider failure to the closed error kind shown to the admin."""
	if isinstance(exc, EgressBlocked):
		return "dns" if exc.reason == "dns" else "address_not_allowed"
	if isinstance(exc, ProviderTimeout):
		return "timeout"
	if isinstance(exc, ProviderAuthError):
		return "auth"
	if isinstance(exc, ProviderUnreachable):
		return "dns"
	if isinstance(exc, ProviderBadResponse):
		return exc.detail if exc.detail in ERROR_KINDS else "bad_response"
	if exc.kind in ("rate_limit", "context_length", "content_filter"):
		return "http_4xx"
	return "bad_response"


def run_probe(client, slot: Slot, clock: Callable[[], float] = time.monotonic) -> ProbeResult:
	"""Send one tiny request. Raises ProviderError; the caller turns it into a failed result."""
	started = clock()
	dimension: int | None = None
	if slot == "embedding":
		vectors = client.embed([PROBE_TEXT])
		if not vectors or not vectors[0]:
			raise ProviderBadResponse("bad_response")
		dimension = len(vectors[0])
	else:
		options = ChatOptions(max_tokens=PROBE_MAX_TOKENS, temperature=0.0)
		for event in client.chat_stream([ChatMessage("user", PROBE_TEXT)], options):
			if event.kind == "finish":
				break
	return ProbeResult(True, None, int((clock() - started) * 1000), dimension)
