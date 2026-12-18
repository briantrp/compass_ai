from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import frappe

from compass_ai.chat.service import TurnStart
from compass_ai.constants import ROLE_ADMIN, ROLE_USER
from compass_ai.install import ensure_roles
from compass_ai.tests.helpers import as_user, make_user
from compass_ai.types import AIState

ACTIVE = AIState("active", "off_ai")
A, B, NOROLE, ADMIN = (f"p19-{x}@example.com" for x in ("a", "b", "norole", "admin"))


def setup_users() -> None:
	ensure_roles()
	make_user(A, (ROLE_USER,))
	make_user(B, (ROLE_USER,))
	make_user(NOROLE, ("System Manager",))
	make_user(ADMIN, (ROLE_ADMIN,))


def make_conv(owner: str, *, context: tuple[str, str] | None = None, running: bool = False) -> str:
	"""Conversation with a user and an assistant message, written as `owner`."""
	with as_user(owner):
		conv = frappe.get_doc(
			{
				"doctype": "Compass Conversation",
				"title": "t",
				"context_doctype": context[0] if context else "",
				"context_name": context[1] if context else "",
				"last_message_at": frappe.utils.now_datetime(),
			}
		)
		conv.flags.ignore_permissions = True
		conv.insert()
		for role, status in (("user", "done"), ("assistant", "running" if running else "done")):
			msg = frappe.get_doc(
				{"doctype": "Compass Message", "conversation": conv.name, "role": role, "status": status}
			)
			msg.flags.ignore_permissions = True
			msg.insert()
	return conv.name


def message_of(conv: str, role: str = "assistant") -> str:
	return frappe.db.get_value("Compass Message", {"conversation": conv, "role": role}, "name")


def fake_turn() -> TurnStart:
	return TurnStart("c", "u", "a", "compass_chat:a")


def call(user: str, fn, *args, state: AIState = ACTIVE, **kwargs):
	"""Run `fn` as `user` with the AI state patched (no provider needed)."""
	with as_user(user), patch("compass_ai.providers.ai_state", return_value=state):
		return fn(*args, **kwargs)


def with_request(method: str = "GET", authorization: str | None = None):
	headers = {"Authorization": authorization} if authorization else {}
	return patch.object(frappe.local, "request", SimpleNamespace(method=method, headers=headers), create=True)
