from __future__ import annotations

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from compass_ai.compass_ai.doctype.compass_settings.compass_settings import (
	TOOL_KEY,
	added,
	duplicates,
	field_block_problem,
	summary_doctype_problem,
)
from compass_ai.install import ensure_settings
from compass_ai.usage import daily_limit


class TestSettingsPureFunctions(UnitTestCase):
	def test_duplicates_first_seen_order(self) -> None:
		self.assertEqual(duplicates(["b", "a", "b", "a", "c"]), ["b", "a"])

	def test_added_only_new_keys(self) -> None:
		self.assertEqual(added([(1,), (2,)], [(2,), (3,)]), [(3,)])

	def test_summary_problem(self) -> None:
		self.assertEqual(summary_doctype_problem("X", False, False, False), "missing")
		self.assertEqual(summary_doctype_problem("X", True, True, False), "child")
		self.assertEqual(summary_doctype_problem("X", True, False, True), "single")
		self.assertEqual(summary_doctype_problem("Compass Foo", True, False, False), "compass")
		self.assertIsNone(summary_doctype_problem("Customer", True, False, False))

	def test_field_block_problem(self) -> None:
		self.assertEqual(field_block_problem(False, None), "no_doctype")
		self.assertEqual(field_block_problem(True, None), "no_field")
		self.assertEqual(field_block_problem(True, "Password"), "password")
		self.assertIsNone(field_block_problem(True, "Data"))

	def test_tool_key_format(self) -> None:
		self.assertTrue(TOOL_KEY.match("tool:compass:search_records"))
		self.assertTrue(TOOL_KEY.match("skill:app:my-skill"))
		self.assertFalse(TOOL_KEY.match("search_records"))
		self.assertFalse(TOOL_KEY.match("tool:Bad:x"))


class TestCompassSettings(IntegrationTestCase):
	def setUp(self) -> None:
		frappe.db.delete("Singles", {"doctype": "Compass Settings"})
		frappe.clear_cache(doctype="Compass Settings")
		ensure_settings()

	def _doc(self):
		return frappe.get_doc("Compass Settings")

	def test_ensure_settings_twice_keeps_admin_value(self) -> None:
		doc = self._doc()
		self.assertEqual((doc.retention_days, doc.daily_token_limit, doc.enabled), (90, 200000, 0))
		self.assertEqual(doc.rag_state, "off")
		frappe.db.set_single_value("Compass Settings", "retention_days", 30)
		ensure_settings()
		self.assertEqual(int(frappe.db.get_single_value("Compass Settings", "retention_days")), 30)

	def test_save_retention_below_one_raises(self) -> None:
		doc = self._doc()
		doc.retention_days = 0
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_save_negative_token_limit_raises(self) -> None:
		doc = self._doc()
		doc.daily_token_limit = -1
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_save_token_limit_zero_means_unlimited(self) -> None:
		doc = self._doc()
		doc.daily_token_limit = 0
		doc.save()
		self.assertEqual(self._doc().daily_token_limit, 0)
		self.assertIsNone(daily_limit("Administrator"))

	def test_write_actions_off_after_install_and_saved(self) -> None:
		doc = self._doc()
		self.assertFalse(doc.write_actions_enabled)
		doc.write_actions_enabled = 1
		doc.save()
		self.assertEqual(self._doc().write_actions_enabled, 1)

	def test_save_duplicate_app_raises(self) -> None:
		doc = self._doc()
		doc.extend("apps", [{"app": "erpnext"}, {"app": "erpnext"}])
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_save_summary_doctype_rules(self) -> None:
		for bad in ("Gone DocType", "Sales Invoice Item", "System Settings", "Compass Settings"):
			doc = self._doc()
			doc.append("summary_doctypes", {"document_type": bad})
			self.assertRaises(frappe.ValidationError, doc.save)
		doc = self._doc()
		doc.extend("summary_doctypes", [{"document_type": "Customer"}, {"document_type": "Customer"}])
		self.assertRaises(frappe.ValidationError, doc.save)
		doc = self._doc()
		doc.append("summary_doctypes", {"document_type": "Customer"})
		doc.save()

	def test_save_field_block_rules(self) -> None:
		for dt, fn in (("Gone DocType", "x"), ("User", "gone_field"), ("User", "new_password")):
			doc = self._doc()
			doc.append("field_blocks", {"document_type": dt, "fieldname": fn})
			self.assertRaises(frappe.ValidationError, doc.save)
		doc = self._doc()
		doc.extend("field_blocks", [{"document_type": "User", "fieldname": "phone"}] * 2)
		self.assertRaises(frappe.ValidationError, doc.save)
		doc = self._doc()
		doc.append("field_blocks", {"document_type": "User", "fieldname": "phone"})
		doc.save()

	def test_save_stale_rows_do_not_block_unrelated_save(self) -> None:
		doc = self._doc()
		doc.append("summary_doctypes", {"document_type": "Gone DocType"})
		doc.append("field_blocks", {"document_type": "Gone DocType", "fieldname": "gone_field"})
		doc.flags.ignore_validate = True
		doc.save()
		doc = self._doc()
		doc.retention_days = 45
		doc.save()
		self.assertEqual(int(self._doc().retention_days), 45)

	def test_save_tool_override_key_format_and_duplicates(self) -> None:
		doc = self._doc()
		doc.append("tool_overrides", {"tool_key": "tool:compass:search_records"})
		doc.save()
		for bad in ("search_records", "tool:Bad:x"):
			doc = self._doc()
			doc.append("tool_overrides", {"tool_key": bad})
			self.assertRaises(frappe.ValidationError, doc.save)
		doc = self._doc()
		doc.append("tool_overrides", {"tool_key": "tool:compass:search_records"})
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_save_writes_version_row(self) -> None:
		doc = self._doc()
		doc.retention_days = 11
		doc.save(ignore_version=False)
		doc = self._doc()
		doc.retention_days = 12
		doc.save(ignore_version=False)
		self.assertTrue(frappe.db.exists("Version", {"ref_doctype": "Compass Settings"}))
