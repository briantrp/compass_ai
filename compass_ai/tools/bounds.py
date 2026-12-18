"""Size limits for tool results."""

from __future__ import annotations

import dataclasses
import json

from compass_ai.constants import TOOL_RESULT_MAX_CHARS, TOOL_RESULT_MAX_ROWS
from compass_ai.types import ToolResult


def _size(data: object) -> int:
	return len(json.dumps(data, default=str))


def bound_result(result: ToolResult) -> ToolResult:
	data, truncated = result.data, False
	if isinstance(data, list) and len(data) > TOOL_RESULT_MAX_ROWS:
		data, truncated = data[:TOOL_RESULT_MAX_ROWS], True
	elif isinstance(data, dict):
		data = dict(data)
		for key, value in data.items():
			if isinstance(value, list) and len(value) > TOOL_RESULT_MAX_ROWS:
				data[key] = value[:TOOL_RESULT_MAX_ROWS]
				truncated = True
	while isinstance(data, list | dict) and _size(data) > TOOL_RESULT_MAX_CHARS:
		lists = [data] if isinstance(data, list) else [v for v in data.values() if isinstance(v, list)]
		lists = [lst for lst in lists if lst]
		if not lists:
			break
		max(lists, key=len).pop()
		truncated = True
	if isinstance(data, str) and len(data) > TOOL_RESULT_MAX_CHARS:
		data, truncated = data[:TOOL_RESULT_MAX_CHARS], True
	elif isinstance(data, list | dict) and _size(data) > TOOL_RESULT_MAX_CHARS:
		data, truncated = json.dumps(data, default=str)[:TOOL_RESULT_MAX_CHARS], True
	if not truncated:
		return result
	return dataclasses.replace(result, data=data, truncated=True)
