from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import patch

import frappe


def make_user(email: str, roles: tuple[str, ...] = ()) -> str:
	"""Create or reset a System User with exactly `roles`. Test setup only."""
	if frappe.db.exists("User", email):
		user = frappe.get_doc("User", email)
		user.set("roles", [])
	else:
		user = frappe.new_doc("User")
		user.email = email
		user.first_name = email.split("@")[0]
	user.user_type = "System User"
	user.send_welcome_email = 0
	for role in roles:
		user.append("roles", {"role": role})
	user.flags.ignore_permissions = True
	user.save()
	return user.name


@contextmanager
def as_user(user: str) -> Iterator[None]:
	previous = frappe.session.user
	frappe.set_user(user)
	try:
		yield
	finally:
		frappe.set_user(previous)


def allow_records(case, *apps: str) -> None:
	"""Switch Kai's record access on for `apps` during one test (the per-app switch is off by default)."""
	patcher = patch("compass_ai.app_access.records_apps", return_value=frozenset(apps))
	patcher.start()
	case.addCleanup(patcher.stop)
