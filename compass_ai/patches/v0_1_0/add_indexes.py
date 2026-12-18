from __future__ import annotations

from compass_ai.install import ensure_indexes


def execute() -> None:
	ensure_indexes()  # add_index commits by itself: nothing else may run in this patch
