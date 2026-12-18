"""Which DocTypes of which app are indexed (design 5a.6). Hook entry wins, else a safe default."""

from __future__ import annotations

from dataclasses import dataclass

import frappe

from compass_ai.constants import CACHE_INDEXED_DOCTYPES
from compass_ai.extensions import KnowledgeSource, knowledge_sources
from compass_ai.field_rules import INDEXABLE_FIELDTYPES

ATTACHMENT_APPS_KEY = "compass:attachment_apps"
EXCLUDED_PREFIXES = ("Compass ",)  # never indexed, even when a hook names it
DEFAULT_EXCLUDED_PREFIXES = ("Compass ", "Flow ")


@dataclass(frozen=True, slots=True)
class SourceSpec:
	app: str
	doctypes: tuple[str, ...]
	attachments: bool


def _valid_hook_doctype(doctype: str) -> bool:
	if doctype.startswith(EXCLUDED_PREFIXES):
		frappe.logger("compass_ai").warning("knowledge source dropped: reserved prefix")
		return False
	flags = frappe.db.get_value("DocType", doctype, ["issingle", "istable", "is_virtual"], as_dict=True)
	if not flags or flags.issingle or flags.istable or flags.is_virtual:
		frappe.logger("compass_ai").warning("knowledge source dropped: %s unusable", doctype)
		return False
	return True


def _default_doctypes(app: str) -> tuple[str, ...]:
	if app == "frappe":
		return ()
	modules = frappe.get_module_list(app)
	if not modules:
		return ()
	dt = frappe.qb.DocType("DocType")
	rows = (
		frappe.qb.from_(dt)
		.select(dt.name)
		.where(dt.module.isin(modules))
		.where((dt.issingle == 0) & (dt.istable == 0) & (dt.is_virtual == 0) & (dt.custom == 0))
		.run()
	)
	names = [r[0] for r in rows if not r[0].startswith(DEFAULT_EXCLUDED_PREFIXES)]
	if not names:
		return ()
	df = frappe.qb.DocType("DocField")
	with_text = (
		frappe.qb.from_(df)
		.select(df.parent)
		.distinct()
		.where(df.parent.isin(names) & df.fieldtype.isin(list(INDEXABLE_FIELDTYPES)))
		.run()
	)
	return tuple(sorted(r[0] for r in with_text))


def _specs() -> dict[str, SourceSpec]:
	hooked = {s.app: s for s in knowledge_sources()}
	specs: dict[str, SourceSpec] = {}
	for app in frappe.get_installed_apps():
		hook: KnowledgeSource | None = hooked.get(app)
		if hook is not None:
			doctypes = tuple(d for d in hook.doctypes if _valid_hook_doctype(d))
			specs[app] = SourceSpec(app, doctypes, hook.attachments)
		else:
			specs[app] = SourceSpec(app, _default_doctypes(app), False)
	return specs


def indexed_doctypes() -> dict[str, str]:
	"""DocType to app. Cached; `invalidate_indexed_doctypes` resets it."""
	cached = frappe.cache.get_value(CACHE_INDEXED_DOCTYPES)
	if cached is not None:
		return cached
	result = {dt: spec.app for spec in _specs().values() for dt in spec.doctypes}
	frappe.cache.set_value(CACHE_INDEXED_DOCTYPES, result)
	return result


def doctypes_of(app: str) -> tuple[str, ...]:
	return tuple(dt for dt, a in indexed_doctypes().items() if a == app)


def attachments_enabled(app: str) -> bool:
	apps = frappe.cache.get_value(ATTACHMENT_APPS_KEY)
	if apps is None:
		apps = [spec.app for spec in _specs().values() if spec.attachments]
		frappe.cache.set_value(ATTACHMENT_APPS_KEY, apps)
	return app in apps


def app_of(doctype: str) -> str | None:
	return indexed_doctypes().get(doctype)


def invalidate_indexed_doctypes() -> None:
	frappe.cache.delete_value(CACHE_INDEXED_DOCTYPES)
	frappe.cache.delete_value(ATTACHMENT_APPS_KEY)
