"""Try a new draft before it is proposed, so that the model learns in time what is missing.

Only the controller of the DocType runs. Hooks of apps, notifications, webhooks and server scripts
do not: nothing was approved yet. Saving after approval runs all of them and checks again."""

from __future__ import annotations

from typing import Final

import frappe

from compass_ai.actions import sandbox, targets
from compass_ai.actions.targets import Refused

CONTROLLER_METHODS: Final = ("before_insert", "before_validate", "validate", "before_save")
EMPTY: Final = (None, "", 0)


def _save_checks(doc) -> None:
	"""The part of Document.insert that comes before the row is written."""
	doc.set("__islocal", True)
	doc._action = "save"
	doc.flags.in_insert = True
	doc._set_defaults()
	doc.set_user_and_timestamp()
	doc.set_docstatus()
	doc._validate_links()  # also fills the fetch_from fields
	# no name is drawn (a series would count up), but rows need a parent to pass the mandatory check
	doc.name = doc.name or "new-document"
	doc.set_parent_in_children()
	for method in CONTROLLER_METHODS:
		# not run_method: that would also run hooks, notifications, webhooks and server scripts
		if callable(controller := getattr(doc, method, None)):
			controller()
	doc._validate_mandatory()


def _empty_cells(doc, table, user: str) -> list[str]:
	columns = targets.writable_columns(doc.meta, table, user)
	rows = doc.get(table.fieldname) or []
	return [
		f"{table.fieldname}.{name}"
		for name, df in columns.items()
		if df.reqd and any(row.get(name) in EMPTY for row in rows)
	]


def _missing(doc, user: str) -> str:
	"""Field names only: the message of a controller may hold values the model must not see."""
	writable = targets.writable_fields(doc.meta, user, new=True)
	names = [name for name, df in writable.items() if df.reqd and doc.get(name) in EMPTY]
	for fieldname, table in targets.writable_tables(doc.meta, user).items():
		if table.reqd and not doc.get(fieldname):
			names.append(fieldname)
		names += _empty_cells(doc, table, user)
	return ", ".join(names) or "none, check the values"


def check_draft(doc, user: str) -> None:
	"""Raises Refused("would_not_save", <required fields that are empty>)."""
	with sandbox.nothing_kept():
		try:
			_save_checks(doc)
		except frappe.ValidationError as exc:
			raise Refused("would_not_save", _missing(doc, user)) from exc
		except Exception as exc:
			# a controller that needs more than a rehearsal offers: approval still checks everything
			# the class only: a message may hold values of the document
			frappe.logger("compass_ai").warning(
				"draft rehearsal not possible for %s: %s", doc.doctype, type(exc).__name__
			)
