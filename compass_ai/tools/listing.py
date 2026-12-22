"""Flat list of all tools and skills for the admin page (API-12)."""

from __future__ import annotations

from typing import Final

from compass_ai.skills import loader
from compass_ai.tools import registry

LIST_MAX_ITEMS: Final = 500  # assumption, DD API-12


def list_items() -> list[dict]:
	rows = registry.overrides()
	items = []
	for spec in (*registry.catalog().values(), *loader.skill_specs()):
		is_skill = spec.kind == "skill"
		items.append(
			{
				"key": spec.key,
				"kind": spec.kind,
				"origin": "manual" if spec.app == "manual" else spec.origin,
				"name": loader.display_name(spec) if is_skill else spec.name,
				"description": spec.description[:300],
				"enabled": registry.is_enabled(spec, rows) and registry.is_supported(spec),
				"state": "ok" if registry.is_supported(spec) else "unsupported",
			}
		)
	items.sort(key=lambda i: (i["kind"], i["origin"], i["name"]))
	return items[:LIST_MAX_ITEMS]
