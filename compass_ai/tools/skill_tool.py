"""The read-only tool `load_skill`: returns the text of one skill from the catalog."""

from __future__ import annotations

from compass_ai.skills import loader
from compass_ai.types import HandlerReturn, ToolContext


def load_skill(ctx: ToolContext, args: dict) -> HandlerReturn:
	name = args["name"]
	state = loader.skill_state(name)
	if state == "missing":
		return {"ok": False, "error_code": "not_found_or_denied"}
	if state == "disabled":
		return {"ok": False, "error_code": "tool_disabled"}
	text = loader.load_skill_text(name)
	if text is None:
		return {"ok": False, "error_code": "not_found_or_denied"}
	# plain text, not a dict: registry.bound_result would cut a dict larger than 8'000 JSON characters
	# into a broken string, text up to SKILL_MAX_CHARS passes unchanged
	return {"ok": True, "data": text}
