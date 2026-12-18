from __future__ import annotations

import dataclasses

import frappe

from compass_ai.tests.helpers import as_user, make_user
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context

from .test_registry import RegistryCase, spec

A, B = "reg-a@example.com", "reg-b@example.com"


class TestRegistryPermissions(RegistryCase):
	def setUp(self):
		super().setUp()
		make_user(A, ("Desk User",))
		make_user(B, ("Desk User",))
		with as_user(A):
			todo = frappe.get_doc({"doctype": "ToDo", "description": "mine", "allocated_to": A})
			todo.insert()
			self.todo = todo.name
		# read_only() needs a clean transaction, so the fixture must be committed (removed in tearDown)
		frappe.db.commit()
		self.add(dataclasses.replace(spec("read_todo", handler="read_todo"), parameters={"type": "object"}))

	def tearDown(self):
		frappe.delete_doc("ToDo", self.todo, force=True, ignore_permissions=True)
		frappe.db.commit()
		super().tearDown()

	def call_as(self, user: str, name: str, ctx_user: str | None = None):
		with as_user(user):
			ctx = new_tool_context(ctx_user or user, "c", "m", frozenset())
			return registry.call("read_todo", f'{{"name": "{name}"}}', ctx)

	def test_owner_reads_other_user_and_missing_get_same_answer(self):
		self.assertTrue(self.call_as(A, self.todo).ok)
		denied = self.call_as(B, self.todo)
		missing = self.call_as(B, "does-not-exist-0")
		self.assertEqual(denied.error_code, "not_found_or_denied")
		self.assertEqual(denied, missing)

	def test_context_user_must_be_session_user(self):
		r = self.call_as(A, self.todo, ctx_user=B)
		self.assertEqual(r.error_code, "not_found_or_denied")
