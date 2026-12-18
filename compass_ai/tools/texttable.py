"""Compact text tables for tool results.

bound_result cuts every list at 20 rows. Some tools must show more (50 groups, 50 report rows), so they
return one text block that this module keeps under a character budget. Cells hold document data: the
column separator and line breaks are removed so a value can never forge a row."""

from __future__ import annotations

from collections.abc import Sequence

from compass_ai.constants import TOOL_TABLE_MAX_CHARS

SEPARATOR = " | "


def clean_cell(value: object, max_chars: int) -> str:
	text = "" if value is None else str(value)
	return " ".join(text.replace("|", "/").split())[:max_chars]


def render(
	headers: Sequence[str],
	rows: Sequence[Sequence[object]],
	cell_max_chars: int,
	budget: int = TOOL_TABLE_MAX_CHARS,
) -> tuple[str, int]:
	"""Return (text, number of rows shown). Rows beyond the budget are dropped, never cut in half."""
	lines = [SEPARATOR.join(clean_cell(h, 60) for h in headers)]
	used = len(lines[0]) + 1
	shown = 0
	for row in rows:
		line = SEPARATOR.join(clean_cell(c, cell_max_chars) for c in row)
		if used + len(line) + 1 > budget:
			break
		lines.append(line)
		used += len(line) + 1
		shown += 1
	return "\n".join(lines), shown
