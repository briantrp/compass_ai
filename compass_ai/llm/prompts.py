"""Prompt helpers that need no Frappe: untrusted wrapping, history fitting, token estimate."""

from __future__ import annotations

import math
import re
import secrets
from collections.abc import Sequence
from dataclasses import dataclass

from compass_ai.constants import HISTORY_MAX_MESSAGES, PROMPT_BUDGET_TOKENS
from compass_ai.types import ChatMessage


def estimate_tokens(text: str) -> int:
	# one formula for every caller, so budgets and usage estimates agree
	return math.ceil(len(text) / 3)


def new_nonce() -> str:
	return secrets.token_hex(4)


def wrap_untrusted(text: str, source: str, nonce: str) -> str:
	"""Fence data from documents so it cannot close the fence itself (the nonce is unknown to the data)."""
	safe_text = text.replace("</untrusted", "<\u200b/untrusted")
	safe_source = re.sub(r"[^a-z0-9_:.-]", "_", source)
	return f'<untrusted source="{safe_source}" id="{nonce}">\n{safe_text}\n</untrusted id="{nonce}">'


@dataclass(frozen=True, slots=True)
class FitResult:
	messages: tuple[ChatMessage, ...]
	cut: bool


def fit_history(
	messages: Sequence[ChatMessage],
	budget_tokens: int = PROMPT_BUDGET_TOKENS,
	max_messages: int = HISTORY_MAX_MESSAGES,
) -> FitResult:
	kept: list[ChatMessage] = []
	used = 0
	for message in reversed(messages):
		used += estimate_tokens(message.content)
		if used > budget_tokens or len(kept) >= max_messages:
			break
		kept.append(message)
	kept.reverse()
	while kept and kept[0].role != "user":
		kept.pop(0)  # a history that starts with an answer confuses providers
	return FitResult(tuple(kept), len(kept) < len(messages))
