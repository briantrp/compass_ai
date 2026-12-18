from __future__ import annotations

import frappe
from frappe.utils import add_days, now_datetime

from compass_ai.tests.helpers import as_user, make_user


def make_conversation(owner: str, age_days: int, with_last: bool = True, running: bool = False) -> str:
	"""Conversation created and last active `age_days` ago, optionally with a running answer."""
	with as_user(owner):
		conv = frappe.get_doc({"doctype": "Compass Conversation", "title": "t"})
		conv.flags.ignore_permissions = True
		conv.insert()
		for role, status in (("user", "done"), ("assistant", "running" if running else "done")):
			msg = frappe.get_doc(
				{"doctype": "Compass Message", "conversation": conv.name, "role": role, "status": status}
			)
			msg.flags.ignore_permissions = True
			msg.insert()
	when = add_days(now_datetime(), -age_days)
	frappe.db.set_value(
		"Compass Conversation",
		conv.name,
		{"creation": when, "last_message_at": when if with_last else None},
		update_modified=False,
	)
	return conv.name


def setup_settings(days: int) -> None:
	frappe.db.set_single_value("Compass Settings", "enabled", 1)
	frappe.db.set_single_value("Compass Settings", "retention_days", days)


__all__ = ["make_conversation", "make_user", "setup_settings"]
