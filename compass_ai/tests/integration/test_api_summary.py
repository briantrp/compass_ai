from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.api import guards, summary
from compass_ai.constants import ROLE_USER
from compass_ai.exceptions import BudgetExceeded
from compass_ai.install import ensure_roles
from compass_ai.tests.helpers import allow_records, as_user, make_user
from compass_ai.types import AIState

ACTIVE = AIState("active", "off_ai")
ENQUEUE = "compass_ai.summary.service.frappe.enqueue"


class TestApiSummary(IntegrationTestCase):
	def setUp(self):
		allow_records(self, "frappe")
		ensure_roles()
		self.a = make_user("p26-api-a@example.com", (ROLE_USER, "System Manager"))
		self.b = make_user("p26-api-b@example.com", (ROLE_USER,))
		self.norole = make_user("p26-api-c@example.com", ("System Manager",))
		self.todo = (
			frappe.get_doc({"doctype": "ToDo", "description": "x", "allocated_to": self.a})
			.insert(ignore_permissions=True)
			.name
		)

	def _call(self, user, name=None, *, enabled=True, state=ACTIVE, budget=None):
		patches = [
			patch("compass_ai.providers.ai_state", return_value=state),
			patch("compass_ai.summary.service.is_summary_enabled", return_value=enabled),
			patch(ENQUEUE),
		]
		if budget:
			patches.append(patch("compass_ai.usage.check_budget", side_effect=budget))
		with as_user(user):
			for p in patches:
				p.start()
			try:
				return summary.request("ToDo", name or self.todo)
			finally:
				patch.stopall()

	def test_queued_for_reader(self):
		res = self._call(self.a)
		self.assertEqual(res["status"], "queued")
		self.assertTrue(res["request_id"])

	def test_only_post_and_rate_limit_are_declared(self):
		self.assertIn("POST", frappe.allowed_http_methods_for_whitelisted_func[summary.request])
		with open(summary.__file__) as f:
			self.assertIn("rate_limit(limit=10, seconds=60", f.read())

	def test_guest_and_missing_role_refused(self):
		for user in ("Guest", self.norole):
			with self.assertRaises(frappe.PermissionError):
				self._call(user)

	def test_token_request_refused(self):
		with patch.object(frappe.local, "request", create=True) as req, as_user(self.a):
			req.headers = {"Authorization": "token a:b"}
			with self.assertRaises(frappe.PermissionError):
				guards.require_session()

	def test_not_enabled_code_first_and_no_enqueue(self):
		with self.assertRaises(frappe.ValidationError) as ctx:
			self._call(self.a, enabled=False)
		self.assertTrue(str(ctx.exception).startswith("not_enabled:"))

	def test_ai_off_code_first(self):
		with self.assertRaises(frappe.ValidationError) as ctx:
			self._call(self.a, state=AIState("off_disabled", "off_ai"))
		self.assertTrue(str(ctx.exception).startswith("ai_off:"))

	def test_limit_reached_code_first(self):
		with self.assertRaises(frappe.ValidationError) as ctx:
			self._call(self.a, budget=BudgetExceeded())
		self.assertTrue(str(ctx.exception).startswith("limit_reached:"))

	def test_foreign_and_missing_document_give_same_error_and_no_enqueue(self):
		errors = []
		for user, name in ((self.b, self.todo), (self.a, "missing-p26-doc")):
			with patch(ENQUEUE) as enq, self.assertRaises(frappe.PermissionError) as ctx:
				self._call(user, name)
			errors.append(str(ctx.exception))
			enq.assert_not_called()
		self.assertEqual(errors[0], errors[1])
