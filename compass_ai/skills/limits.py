"""Skill limits shared by the DocType controller and the loader (no Frappe import)."""

from __future__ import annotations

from typing import Final

from compass_ai.constants import SKILL_MAX_CHARS

SKILL_NAME_RE: Final = r"^[a-z0-9_-]{1,60}$"
DESCRIPTION_MAX_CHARS: Final = 300
# DD 4 says 20'000, but load_skill returns SKILL_MAX_CHARS: more would be lost silently
INSTRUCTIONS_MAX_CHARS: Final = SKILL_MAX_CHARS
SKILL_FILE_MAX_BYTES: Final = 20 * 1024
MANUAL_SKILLS_MAX: Final = 200
CATALOG_DESC_MAX_CHARS: Final = 160
