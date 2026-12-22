"""Shared setup for the write tool tests: the test DocTypes, two users and the switches."""

from __future__ import annotations

import json

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.actions import service
from compass_ai.constants import ROLE_USER
from compass_ai.install import ensure_roles
from compass_ai.tests.factories import _ensure_doctype, make_test_doctypes
from compass_ai.tests.helpers import allow_records, as_user, make_user
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context
from compass_ai.types import ToolContext, ToolResult

SUBMITTABLE = "Actiontest Submit"
NUMBERS = "Actiontest Numbers"
OWNER, OTHER, PRIV = "act-owner@example.com", "act-other@example.com", "act-priv@example.com"
SETTINGS = "Compass Settings"


def set_switch(on: bool) -> None:
	frappe.db.set_single_value(SETTINGS, {"enabled": 1, "write_actions_enabled": int(on)})
	frappe.clear_document_cache(SETTINGS, SETTINGS)


class ActionCase(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_roles()
		cls.names = make_test_doctypes()
		cls.parent, cls.base = cls.names["parent"], cls.names["base"]
		_ensure_doctype(
			SUBMITTABLE,
			[{"fieldname": "title", "fieldtype": "Data", "label": "Title"}],
			is_submittable=1,
			permissions=[{"role": cls.base, "read": 1, "write": 1, "create": 1, "submit": 1}],
		)
		_ensure_doctype(
			NUMBERS,
			[
				{"fieldname": "qty", "fieldtype": "Int", "label": "Qty"},
				{"fieldname": "rate", "fieldtype": "Float", "label": "Rate"},
				{"fieldname": "ok", "fieldtype": "Check", "label": "Ok"},
			],
			module="Custom",  # also shows that a site DocType in this module can be proposed
			permissions=[{"role": cls.base, "read": 1, "write": 1, "create": 1}],
		)
		frappe.db.commit()

	def setUp(self):
		frappe.db.rollback()
		self.addCleanup(self._reset)
		allow_records(self, "frappe")  # a DocType in module Custom counts as Frappe's
		make_user(OWNER, (ROLE_USER, self.base))
		make_user(OTHER, (ROLE_USER, self.base))
		make_user(PRIV, (ROLE_USER, self.base, self.names["priv"]))
		set_switch(True)
		registry.clear_catalog_cache()

	def _reset(self) -> None:
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def make_doc(self, doctype: str = "", **values):
		values.setdefault("title", "Old title")
		return frappe.get_doc({"doctype": doctype or self.parent, **values}).insert(ignore_permissions=True)

	def ctx(self, user: str, **kw) -> ToolContext:
		base = new_tool_context(
			user, kw.get("conversation", "conv-1"), kw.get("message", "msg-1"), frozenset()
		)
		return base

	def call(self, tool: str, args: dict, user: str = OWNER, ctx: ToolContext | None = None) -> ToolResult:
		with as_user(user):
			return registry.call(tool, json.dumps(args), ctx or self.ctx(user))

	def propose_update(self, doc, changes: dict, user: str = OWNER) -> str:
		args = {"doctype": doc.doctype, "name": doc.name, "changes": changes}
		result = self.call("update_document", args, user)
		self.assertTrue(result.ok, result.data)
		return result.action

	def approve(self, name: str, user: str = OWNER, payload: dict | None = None) -> dict:
		with as_user(user):
			return service.approve(name, payload)

	def title_of(self, doc) -> str:
		return frappe.db.get_value(doc.doctype, doc.name, "title")
