"""Shared base for the tests of the lookup, aggregate, timeline, work and report tools."""

from __future__ import annotations

import json

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.tests.helpers import as_user
from compass_ai.tests.tool_fixtures import (
	PARTY_ONE,
	PARTY_TWO,
	drop_tool_data,
	make_tool_doctypes,
	make_tool_users,
)
from compass_ai.tests.tool_fixtures_more import (
	ORDER,
	drop_order_data,
	make_order,
	make_order_doctype,
)
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context


def run(user: str, tool: str, args: dict):
	"""Full path through the registry, as the chat loop calls it."""
	with as_user(user):
		ctx = new_tool_context(user, "c", "m", frozenset())
		return registry.call(tool, json.dumps(args), ctx)


class MoreToolsCase(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_tool_doctypes()
		make_tool_users()
		make_order_doctype()
		cls.o1 = make_order("Order one", PARTY_ONE, 100, posting_date="2026-12-03", margin=10)
		cls.o2 = make_order("Order two", PARTY_ONE, 200, posting_date="2026-12-20", qty=4, margin=20)
		cls.o3 = make_order("Order eur", PARTY_ONE, 50, currency="EUR", posting_date="2026-11-10")
		cls.o4 = make_order("Order other", PARTY_TWO, 1000, posting_date="2026-12-11", status="Closed")
		frappe.db.commit()  # read_only() in the registry needs a clean transaction

	@classmethod
	def tearDownClass(cls):
		drop_order_data()
		drop_tool_data()
		super().tearDownClass()

	def setUp(self):
		frappe.db.rollback()
		registry.clear_catalog_cache()


__all__ = ["ORDER", "MoreToolsCase", "run"]
