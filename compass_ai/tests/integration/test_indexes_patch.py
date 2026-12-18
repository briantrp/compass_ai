from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai import install
from compass_ai.patches.v0_1_0 import add_indexes


def _index_columns(table: str) -> list[list[str]]:
	rows = frappe.db.sql(f"SHOW INDEX FROM `tab{table}`", as_dict=True)  # noqa: S608
	by_name: dict[str, list[str]] = {}
	for r in rows:
		by_name.setdefault(r["Key_name"], []).append(r["Column_name"])
	return list(by_name.values())


class TestIndexesPatch(IntegrationTestCase):
	def test_patch_runs_twice_and_index_exists(self):
		add_indexes.execute()
		add_indexes.execute()
		self.assertIn(["conversation", "creation"], _index_columns("Compass Message"))
		self.assertIn(["last_message_at"], _index_columns("Compass Conversation"))

	def test_ensure_indexes_skips_missing_table(self):
		with (
			patch.object(install, "INDEXES", (("Compass No Such Doctype", ["a"]),)),
			patch("compass_ai.install.frappe.db.add_index") as add,
		):
			install.ensure_indexes()
			add.assert_not_called()
