"""Prompt assembly (design 5.8). Document text only ever enters inside an untrusted block."""

from __future__ import annotations

import json
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from compass_ai.chat.context import ContextBlock
from compass_ai.chat.prompt_text import CORE_PROMPT, PROPOSAL_WAITS, tool_guide
from compass_ai.constants import SKILL_MAX_CHARS
from compass_ai.llm.prompts import fit_history, wrap_untrusted
from compass_ai.tools.registry import ERROR_TEXTS
from compass_ai.types import ChatMessage, ToolCall, ToolResult


@dataclass(frozen=True, slots=True)
class Assembled:
	messages: list[ChatMessage]
	history_cut: bool


def assemble(
	question: str,
	*,
	blocks: Sequence[ContextBlock],
	history: Sequence[ChatMessage],
	contributions: Sequence[str],
	skill_lines: Sequence[str],
	nonce: str,
	today: str,
	tz: str,
	lang: str,
	page_note: str = "",
	tools_offered: bool = True,
	offered_tools: Collection[str] = (),
) -> Assembled:
	meta = [*contributions, f"Today: {today}. Time zone: {tz}. User language: {lang}."]
	guide = tool_guide(offered_tools, bool(skill_lines)) if tools_offered else ""
	core = f"{CORE_PROMPT}\n\n{guide}" if guide else CORE_PROMPT
	messages = [ChatMessage("system", core), ChatMessage("system", "\n\n".join(meta))]
	if not tools_offered:
		# without this the model announces a lookup it cannot do and the turn ends without an answer
		messages.append(
			ChatMessage(
				"system",
				"No lookup tools are enabled on this site. Never say you will look something up. "
				"Answer only from the conversation and from the open document if one is given. "
				"For anything else say plainly that you cannot look up data because the administrator "
				"has switched the tools off.",
			)
		)
	if page_note:
		messages.append(ChatMessage("system", page_note))  # trusted text only, data stays in the block
	if skill_lines:
		messages.append(ChatMessage("system", "Skills you can load:\n" + "\n".join(skill_lines)))
	fit = fit_history(history)
	messages.extend(fit.messages)
	parts = [wrap_untrusted(b.text, f"context:{b.doctype.lower()}", nonce) for b in blocks]
	parts.append(f"Question:\n{question}")
	messages.append(ChatMessage("user", "\n\n".join(parts)))
	return Assembled(messages, fit.cut)


def _skill_block(call: ToolCall, data: object) -> str | None:
	"""Skill text is trusted configuration but still a tool message, never a system message."""
	if not isinstance(data, str):
		return None
	try:
		name = str(json.loads(call.arguments).get("name", ""))
	except (ValueError, AttributeError):
		name = ""
	# a hook skill name holds one slash, nothing else outside the name rule
	safe = name if re.fullmatch(r"[a-z0-9_-]{1,60}(/[a-z0-9_-]{1,60})?", name) else "skill"
	text = data[:SKILL_MAX_CHARS].replace("</skill", "<\u200b/skill")
	return f'<skill name="{safe}">\n{text}\n</skill>'


def tool_message(call: ToolCall, result: ToolResult, nonce: str) -> ChatMessage:
	if result.action:
		# our own fixed text: inside an untrusted block the model would be told to ignore it
		return ChatMessage("tool", PROPOSAL_WAITS, tool_call_id=call.id)
	if call.name == "load_skill" and result.ok:
		block = _skill_block(call, result.data)
		if block is not None:
			return ChatMessage("tool", block, tool_call_id=call.id)
	if result.ok:
		body = wrap_untrusted(
			json.dumps(result.data, ensure_ascii=False, default=str), f"tool:{call.name}", nonce
		)
	elif result.error_code in ERROR_TEXTS:
		# fixed text, never the exception text and not untrusted: it is ours
		body = ERROR_TEXTS[result.error_code].format(field="arguments")
	else:
		body = ERROR_TEXTS["tool_failed"]
	return ChatMessage("tool", body, tool_call_id=call.id)
