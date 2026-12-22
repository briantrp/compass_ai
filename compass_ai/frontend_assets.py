from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

ASSET_BASE: Final = "/assets/compass_ai/frontend/"
MAX_PRELOAD: Final = 20

log = logging.getLogger("compass_ai")


@dataclass(frozen=True, slots=True)
class EntryAssets:
	"""Ready-to-use URLs of one Vite entry (hashed file names, so no ?v= is needed)."""

	js: str
	css: tuple[str, ...]
	preload: tuple[str, ...]


def asset_url(file: str) -> str:
	if file.startswith("/") or ".." in file.split("/"):
		raise ValueError(f"invalid asset path: {file!r}")
	return ASSET_BASE + file


def manifest_path() -> Path:
	return Path(__file__).resolve().parent / "public" / "frontend" / ".vite" / "manifest.json"


def read_manifest(path: Path) -> dict[str, Any] | None:
	try:
		mtime = path.stat().st_mtime_ns
	except OSError:
		log.warning("Vite manifest missing: %s", path)
		return None
	return _read_cached(str(path), mtime)


@lru_cache(maxsize=4)
def _read_cached(path: str, mtime_ns: int) -> dict[str, Any] | None:
	# mtime_ns is part of the cache key so a rebuild is picked up without a restart
	try:
		data = json.loads(Path(path).read_text(encoding="utf-8"))
	except (OSError, ValueError):
		log.warning("Vite manifest unreadable: %s", path)
		return None
	if not isinstance(data, dict):
		log.warning("Vite manifest is not an object: %s", path)
		return None
	return data


def _collect_imports(manifest: dict[str, Any], entry: str) -> list[str]:
	seen: set[str] = set()
	files: list[str] = []
	stack = list(manifest.get(entry, {}).get("imports", []))
	while stack:
		key = stack.pop(0)
		if key in seen or not isinstance(manifest.get(key), dict):
			continue
		seen.add(key)
		chunk = manifest[key]
		file = chunk.get("file")
		if isinstance(file, str) and file not in files:
			files.append(file)
		stack.extend(chunk.get("imports", []))
	return files[:MAX_PRELOAD]


def entry_assets(manifest: dict[str, Any], entry: str) -> EntryAssets | None:
	chunk = manifest.get(entry)
	if not isinstance(chunk, dict) or not isinstance(chunk.get("file"), str):
		return None
	css = tuple(asset_url(f) for f in chunk.get("css", []) if isinstance(f, str))
	preload = tuple(asset_url(f) for f in _collect_imports(manifest, entry))
	return EntryAssets(js=asset_url(chunk["file"]), css=css, preload=preload)


def page_entry(path: str) -> str:
	"""The Vite entry for a /compass page: settings, skills and agents share a bundle, the rest is chat."""
	for prefix in (SETTINGS_PATH_PREFIX, AGENTS_PATH_PREFIX):
		if path == prefix or path.startswith(prefix + "/"):
			return MAIN_ENTRY
	return CHAT_ENTRY


def entry_file(manifest: dict[str, Any], entry: str) -> str | None:
	chunk = manifest.get(entry)
	if not isinstance(chunk, dict) or not isinstance(chunk.get("file"), str):
		return None
	return asset_url(chunk["file"])


MAIN_ENTRY: Final = "src/main.ts"
CHAT_ENTRY: Final = "src/chat/main.ts"
BUBBLE_ENTRY: Final = "src/bubble.ts"
# the settings pages are built with Tailwind 3 and Frappe UI, the chat page with Tailwind 4 (two CSS pipelines)
SETTINGS_PATH_PREFIX: Final = "/compass/settings"
AGENTS_PATH_PREFIX: Final = "/compass/agents"

FONTS_ENTRY: Final = "src/styles/fonts.css"


@dataclass(frozen=True, slots=True)
class DeskAssets:
	"""What the desk launcher needs to load the chat panel on first open (never at desk start)."""

	bubble_js: str
	bubble_css: tuple[str, ...]
	fonts_css: str
	preload: tuple[str, ...]


def desk_assets(manifest: dict[str, Any] | None) -> DeskAssets | None:
	"""Launcher data from the Vite manifest, or None while the bubble entry is not built."""
	if not manifest:
		return None
	bubble = entry_assets(manifest, BUBBLE_ENTRY)
	if bubble is None:
		return None
	# fonts are optional: a missing entry only costs the web fonts, not the panel
	fonts = entry_file(manifest, FONTS_ENTRY) or ""
	return DeskAssets(bubble_js=bubble.js, bubble_css=bubble.css, fonts_css=fonts, preload=bubble.preload)
