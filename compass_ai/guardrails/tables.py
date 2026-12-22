"""Passwords in a column below a heading such as "Password", in Markdown and text tables and in CSV.

The text is read line by line. No regular expression spans more than one cell, so the time is linear."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Final

from compass_ai.guardrails import phrases

Bounds = tuple[int, int]
# longer lines are not headings, and an unfinished row is not held back beyond this length
MAX_LINE: Final = 2000
# a line that may still become a heading is kept as context up to this length
_MAX_OPEN_HEADING = 600
_MAX_HEADING = 60
_WORD: Final = re.compile(rf"(?i){phrases.COLUMN_WORDS}")
# "WLAN-Passwort", "User / Password", "Passwort (neu)", but not "Password length" or "Passwort geändert am"
_HEADING: Final = re.compile(
	r"(?i)(?:[^\W\d][\w.&-]{0,30}(?:[ \t]{1,2}|[ \t]?/[ \t]?)){0,3}[\w-]{0,30}?"
	rf"{phrases.COLUMN_WORDS}(?:[ _-]?(?:\d|neu|alt|new|old|initial|wlan|wifi))?"
	r"(?:[ \t]?\([^()]{1,40}\))?:?"
)
_MARKS = " \t\r\ufeff\"'*_`>"
_RULE: Final = re.compile(r"[ \t\r|+:=-]*\Z")  # |---|---| and +----+----+


@dataclass(slots=True)
class _Table:
	delimiter: str
	columns: set[int] = field(default_factory=set)
	leading: bool = False  # the heading starts with "|"
	width: int = 0
	fixed: bool = False  # a rule below the heading was seen: later rows are never headings
	heads: list[Bounds] = field(default_factory=list)  # lines that are enough to read the next row
	last: Bounds | None = None


@dataclass(slots=True)
class _Scan:
	values: list[Bounds]
	table: _Table | None
	line_start: int  # of the last line, which may not be complete


def _cells(text: str, start: int, end: int, delimiter: str) -> list[Bounds]:
	"""Cells of one line. `\\|` does not end a cell, nor does a delimiter inside a quoted CSV cell."""
	cells, begin, pos = [], start, start
	while pos <= end:
		if delimiter != "|" and pos == begin and text.startswith('"', pos, end):
			close = pos
			while (close := text.find('"', close + 1, end)) >= 0 and text.startswith('"', close + 1, end):
				close += 1
			if close < 0:
				# never closed: quotes are ordinary characters in the rest of the line
				for part in text[begin:end].split(delimiter):
					cells.append((begin, begin + len(part)))
					begin += len(part) + 1
				return cells
			pos = close + 1
		stop = text.find(delimiter, pos, end)
		if stop < 0:
			cells.append((begin, end))
			break
		pos = stop + 1
		if delimiter == "|" and stop > begin and text[stop - 1] == "\\":
			continue
		cells.append((begin, stop))
		begin = pos
	return cells


def _is_heading(text: str, cell: Bounds) -> bool:
	name = text[cell[0] : min(cell[1], cell[0] + 2 * _MAX_HEADING)].strip(_MARKS)
	return len(name) <= _MAX_HEADING and bool(_HEADING.fullmatch(name))


def _row(text: str, line: Bounds, table: _Table) -> list[Bounds]:
	cells = _cells(text, *line, table.delimiter)
	if table.delimiter == "|" and text[line[0] : line[1]].lstrip().startswith("|"):
		if table.leading or (table.width and len(cells) > table.width):
			return cells[1:]
	return cells


def _heading(text: str, line: Bounds, delimiter: str) -> _Table | None:
	"""The table that starts with this line, if one of its cells names a password."""
	if line[1] - line[0] > MAX_LINE or not _WORD.search(text, *line):
		return None
	leading = delimiter == "|" and text[line[0] : line[1]].lstrip().startswith("|")
	table = _Table(delimiter, leading=leading)
	cells = _row(text, line, table)
	table.width = len(cells)
	table.columns = {i for i, cell in enumerate(cells) if _is_heading(text, cell)}
	filled = [i for i, (start, end) in enumerate(cells) if text[start:end].strip()]
	# "| Passwort | geheim123 |" is a name and its value, not a heading
	pair = len(filled) == 2 and filled[0] in table.columns
	if not table.columns or (pair and any(_values(text, cells[filled[1]], whole=False))):
		return None
	table.heads = [line]
	return table


def _values(text: str, cell: Bounds, *, whole: bool) -> Iterator[Bounds]:
	"""Words of a cell that look like a password. `whole`: only if the cell is a single value."""
	start, end = cell
	if whole and text[start : start + 1] != '"' and len(text[start:end].split(None, 1)) > 1:
		return
	for match in phrases.COLUMN_VALUE.finditer(text[start:end]):
		yield start + match.start("v"), start + match.end("v")


def _begin(text: str, line: Bounds, table: _Table | None) -> _Table | None:
	"""The table state after reading `line` as a possible heading."""
	if table and table.fixed:
		return table
	found = None
	for delimiter in ("|",) if text.find("|", *line) >= 0 else ("\t", ";", ","):
		if text.find(delimiter, *line) >= 0 and (found := _heading(text, line, delimiter)):
			break
	if found and table and table.delimiter == found.delimiter:
		# a title above the real heading, or a second heading: keep both
		if found.columns <= table.columns:
			return table
		found.columns |= table.columns
		found.heads = [*table.heads, line]
	return found or table


def _pipe_line(text: str, line: Bounds, table: _Table | None) -> _Table | None:
	"""Rules and the end of tables with "|"."""
	if table is None or table.delimiter != "|" or table.fixed:
		return table
	if table.last:
		table = _heading(text, table.last, "|") or _Table("|", last=table.last)
		table.heads = [table.last or table.heads[0], line]
		table.fixed = True
	return table


def _scan(text: str) -> _Scan:
	values: list[Bounds] = []
	table: _Table | None = None
	start = 0
	while True:
		stop = text.find("\n", start)
		line = (start, len(text) if stop < 0 else stop)
		has_pipe = text.find("|", *line) >= 0
		if _RULE.match(text, *line) and text.find("--", *line) >= 0:
			table = _pipe_line(text, line, table)
		elif (table and table.delimiter == "|" and not has_pipe) or not text[slice(*line)].strip(" \r"):
			table = _begin(text, line, None)
		else:
			if table and table.columns:
				cells = _row(text, line, table)
				if table.delimiter != "," or len(cells) >= table.width:
					for index in table.columns:
						if index < len(cells):
							values += _values(text, cells[index], whole=table.delimiter == ",")
			table = _begin(text, line, table)
			if has_pipe and table is None:
				table = _Table("|")
			if table and not table.fixed:
				table.last = line if line[1] - line[0] <= MAX_LINE else None
		if stop < 0:
			return _Scan(values, table, start)
		start = stop + 1


def find_values(text: str) -> list[Bounds]:
	return _scan(text).values if _WORD.search(text) else []


def open_row(text: str) -> int | None:
	"""Where the last line starts, if it can be an unfinished row of a table with passwords."""
	if not _WORD.search(text):
		return None
	scan = _before_last_line(text)
	if scan.table and scan.table.columns and scan.line_start < len(text) <= scan.line_start + MAX_LINE:
		return scan.line_start
	return None


def _before_last_line(text: str) -> _Scan:
	"""The state in front of the last line: an unfinished line must not end or change the table."""
	start = text.rfind("\n") + 1
	if not start:
		return _Scan([], None, 0)
	scan = _scan(text[: start - 1])
	scan.line_start = start
	return scan


def context(text: str, size: int) -> str:
	"""At least the last `size` characters, and what is needed to know the columns of the next row."""
	scan = _before_last_line(text)
	begin = max(0, len(text) - size)
	line_start = text.rfind("\n", 0, begin) + 1
	if scan.table is None and not any(char in text[line_start:] for char in "|\t;,"):
		return text[begin:]
	if begin - line_start > (MAX_LINE if scan.table else _MAX_OPEN_HEADING):
		return text[begin:]
	lines = scan.table.heads if scan.table else []
	if scan.table and scan.table.last and not scan.table.fixed and scan.table.last not in lines:
		lines = [*lines, scan.table.last]
	return "".join(f"{text[start:end]}\n" for start, end in lines if start < line_start) + text[line_start:]
