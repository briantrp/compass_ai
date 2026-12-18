from __future__ import annotations

from collections.abc import Iterator
from typing import Any


def extract(fileobj: Any, keywords: Any, comment_tags: Any, options: Any) -> Iterator[tuple]:
	"""Yield nothing for frontend/.

	Frappe maps `**.vue` and `**.ts` in its core already, but that fits Vue expressions only
	by chance. `scripts/extract-vue-strings.mjs` is the source for the SPA strings.
	"""
	return iter(())
