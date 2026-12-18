"""Skills: text that guides the model. Hook skills are `<folder>/*/SKILL.md` files of an app, manual
skills are `Compass Skill` documents. A skill never grants a tool or a right, the registry checks every call.

Parser and file rules adapted from flow_harness/session/skills.py (MIT, E-19)."""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path
from typing import Literal

import frappe
import yaml

from compass_ai.constants import CACHE_SKILLS_HOOK, SKILL_CATALOG_MAX, SKILL_MAX_CHARS
from compass_ai.extensions import iter_hook_entries
from compass_ai.skills.limits import (
	CATALOG_DESC_MAX_CHARS,
	DESCRIPTION_MAX_CHARS,
	INSTRUCTIONS_MAX_CHARS,
	MANUAL_SKILLS_MAX,
	SKILL_FILE_MAX_BYTES,
	SKILL_NAME_RE,
)
from compass_ai.tools.registry import is_enabled
from compass_ai.types import ToolSpec

SKILLS_CACHE_KEY = CACHE_SKILLS_HOOK
HEAD_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", re.DOTALL)
__all__ = [
	"CATALOG_DESC_MAX_CHARS",
	"DESCRIPTION_MAX_CHARS",
	"INSTRUCTIONS_MAX_CHARS",
	"MANUAL_SKILLS_MAX",
	"SKILL_FILE_MAX_BYTES",
	"SKILL_NAME_RE",
	"catalog_lines",
	"clear_cache",
	"display_name",
	"enabled_skills",
	"hook_skills",
	"load_skill_text",
	"manual_skills",
	"parse_skill_file",
	"skill_specs",
	"skill_state",
]


def _warn(app: str, reason: str) -> None:
	# app and reason only, never file content
	frappe.logger("compass_ai").warning("skill skipped: %s %s", app, reason)


def _oneline(text: object, limit: int) -> str:
	return " ".join(str(text or "").split())[:limit]


def parse_skill_file(text: str) -> tuple[dict, str] | None:
	"""Return (head, body) or None when the head is missing or not a mapping."""
	match = HEAD_RE.match(text)
	if not match:
		return None
	try:
		head = yaml.safe_load(match.group(1))
	except yaml.YAMLError:
		return None
	if not isinstance(head, dict):
		return None
	return head, match.group(2).strip()


def _read_checked(app: str, root: Path, path: Path) -> tuple[dict, str] | None:
	"""Read one SKILL.md with the path, size and head checks. None means skipped (logged)."""
	try:
		real = path.resolve()  # resolves symlinks first, then the containment check
		if not real.is_relative_to(root):
			_warn(app, "outside app folder")
			return None
		if real.stat().st_size > SKILL_FILE_MAX_BYTES:
			_warn(app, "file too large")
			return None
		parsed = parse_skill_file(real.read_text(encoding="utf-8"))
	except (OSError, UnicodeDecodeError):
		_warn(app, "unreadable")
		return None
	if parsed is None:
		_warn(app, "bad head")
		return None
	head, _body = parsed
	name = head.get("name")
	if not (isinstance(name, str) and re.fullmatch(SKILL_NAME_RE, name) and name == path.parent.name):
		_warn(app, "bad name")
		return None
	if not str(head.get("description") or "").strip():
		_warn(app, "no description")
		return None
	return parsed


def _hook_folders() -> list[tuple[str, Path, Path]]:
	out = []
	for app, folder in iter_hook_entries("compass_skills"):
		root = Path(frappe.get_app_path(app)).resolve()
		base = (root / folder).resolve()
		if not base.is_relative_to(root):
			_warn(app, "folder outside app")
			continue
		out.append((app, root, base))
	return out


def hook_skills() -> tuple[ToolSpec, ...]:
	cached = frappe.cache.get_value(SKILLS_CACHE_KEY)
	if cached is not None:
		return tuple(ToolSpec(**d) for d in cached)
	specs: list[ToolSpec] = []
	for app, root, base in _hook_folders():
		for path in sorted(base.glob("*/SKILL.md")):
			parsed = _read_checked(app, root, path)
			if parsed is None:
				continue
			head = parsed[0]
			specs.append(
				ToolSpec(
					name=head["name"],
					description=_oneline(head["description"], DESCRIPTION_MAX_CHARS),
					parameters={},
					handler="",
					read_only=True,
					origin="hook",
					app=app,
					kind="skill",
				)
			)
	frappe.cache.set_value(SKILLS_CACHE_KEY, [dataclasses.asdict(s) for s in specs])
	return tuple(specs)


def manual_skills() -> tuple[ToolSpec, ...]:
	# System context on purpose: the text is guidance for the model, never a return value to a user
	skill = frappe.qb.DocType("Compass Skill")
	rows = (
		frappe.qb.from_(skill)
		.select(skill.skill_name, skill.description)
		.orderby(skill.skill_name)
		.limit(MANUAL_SKILLS_MAX)
		.run(as_dict=True)
	)
	return tuple(
		ToolSpec(
			name=r["skill_name"],
			description=_oneline(r["description"], DESCRIPTION_MAX_CHARS),
			parameters={},
			handler="",
			read_only=True,
			origin="compass",
			app="manual",
			kind="skill",
		)
		for r in rows
	)


def skill_specs() -> tuple[ToolSpec, ...]:
	return (*hook_skills(), *manual_skills())


def display_name(spec: ToolSpec) -> str:
	return f"{spec.app}/{spec.name}" if spec.origin == "hook" else spec.name


def enabled_skills() -> tuple[ToolSpec, ...]:
	specs = [s for s in skill_specs() if is_enabled(s)]
	return tuple(sorted(specs, key=lambda s: s.origin == "hook"))  # manual first, stable


def catalog_lines() -> tuple[str, ...]:
	return tuple(
		f"- {display_name(s)}: {_oneline(s.description, CATALOG_DESC_MAX_CHARS)}"
		for s in enabled_skills()[:SKILL_CATALOG_MAX]
	)


def _find(name: str) -> ToolSpec | None:
	return next((s for s in skill_specs() if display_name(s) == name), None)


def skill_state(name: str) -> Literal["ok", "disabled", "missing"]:
	spec = _find(name)
	if spec is None:
		return "missing"
	return "ok" if is_enabled(spec) else "disabled"


def _hook_text(spec: ToolSpec) -> str | None:
	# path rebuilt from app and folder name, never from the model's argument
	for app, root, base in _hook_folders():
		if app != spec.app:
			continue
		path = base / spec.name / "SKILL.md"
		if not path.exists():
			continue
		parsed = _read_checked(app, root, path)
		if parsed is not None:
			return parsed[1]
	return None


def load_skill_text(name: str) -> str | None:
	spec = _find(name)
	if spec is None or not is_enabled(spec):
		return None
	if spec.origin == "hook":
		text = _hook_text(spec)
	else:
		text = frappe.db.get_value("Compass Skill", spec.name, "instructions")
	return None if text is None else text[:SKILL_MAX_CHARS]


def clear_cache() -> None:
	frappe.cache.delete_value(SKILLS_CACHE_KEY)
