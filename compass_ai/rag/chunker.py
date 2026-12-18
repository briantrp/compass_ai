# Adapted from frappe/flow/knowledge/chunker.py (MIT), Copyright Frappe Technologies and contributors
"""Character-based fixed-size chunking with overlap.

Sizes are character counts. Chunks break on whitespace where possible so a word is not split
across two chunks; text without whitespace falls back to a hard cut at `size`.
"""

from __future__ import annotations

from compass_ai.constants import CHUNK_OVERLAP, CHUNK_SIZE


def chunk_text(text: str, *, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
	if size < 1:
		raise ValueError("size must be >= 1")
	if overlap < 0 or overlap >= size:
		raise ValueError("overlap must be in [0, size)")

	text = text.strip()
	if not text:
		return []
	if len(text) <= size:
		return [text]

	chunks: list[str] = []
	start = 0
	length = len(text)
	while start < length:
		end = min(start + size, length)
		if end < length:
			boundary = max(text.rfind(" ", start, end), text.rfind("\n", start, end))
			if boundary > start:
				end = boundary
		chunk = text[start:end].strip()
		if chunk:
			chunks.append(chunk)
		if end >= length:
			break
		# step back by the overlap, but always advance so the loop ends
		start = max(end - overlap, start + 1)
	return chunks
