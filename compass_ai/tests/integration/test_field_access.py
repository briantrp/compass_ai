from __future__ import annotations

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai import field_access
from compass_ai.constants import MAX_CHILD_ROWS
from compass_ai.field_rules import LINK_MASK
from compass_ai.tests.factories import PARENT, TARGET, as_user, make_test_doctypes, make_user
from compass_ai.types import Chunk

PRIV_USER = "fa-priv@example.com"
BASE_USER = "fa-base@example.com"
NONE_USER = "fa-none@example.com"


def _chunk(field: str, app: str = "frappe", doctype: str = PARENT) -> Chunk:
	return Chunk("c1", app, doctype, "d", field, "h", "text")


class TestFieldAccess(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.t = make_test_doctypes()

	def setUp(self):
		super().setUp()
		make_user(PRIV_USER, (self.t["priv"], self.t["base"]))
		make_user(BASE_USER, (self.t["base"],))
		make_user(NONE_USER, ())
		if not frappe.db.exists(TARGET, "t1"):
			frappe.get_doc({"doctype": TARGET, "title": "t1"}).insert(ignore_permissions=True)
		self.doc = frappe.get_doc(
			{
				"doctype": PARENT,
				"title": "Hello",
				"secret_note": "top secret",
				"api_secret": "pw-value",
				"blocked_field": "blocked value",
				"target": "t1",
				"items": [{"description": f"row {i}"} for i in range(MAX_CHILD_ROWS + 5)],
			}
		).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.db.rollback()

	def _snap(self, user: str):
		with as_user(user):
			return field_access.snapshot(PARENT, self.doc.name, user)

	def test_permlevel_a_sees_b_does_not(self):
		a = self._snap(PRIV_USER)
		b = self._snap(BASE_USER)
		self.assertIn("secret_note", [f.fieldname for f in a.fields])
		self.assertNotIn("secret_note", [f.fieldname for f in b.fields])
		with as_user(BASE_USER):
			names = [f.fieldname for f in field_access.readable_fields(PARENT, BASE_USER)]
		self.assertNotIn("secret_note", names)
		with self.assertRaises(frappe.PermissionError), as_user(NONE_USER):
			field_access.snapshot(PARENT, self.doc.name, NONE_USER)

	def test_link_mask_for_unreadable_target(self):
		a = {f.fieldname: f.value for f in self._snap(PRIV_USER).fields}
		b = {f.fieldname: f.value for f in self._snap(BASE_USER).fields}
		self.assertEqual(a["target"], "t1")
		self.assertEqual(b["target"], LINK_MASK)

	def test_user_permission_restricts_document(self):
		other = frappe.get_doc({"doctype": PARENT, "title": "Other"}).insert(ignore_permissions=True)
		frappe.get_doc(
			{"doctype": "User Permission", "user": BASE_USER, "allow": PARENT, "for_value": self.doc.name}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=BASE_USER)
		self.assertTrue(self._snap(BASE_USER).fields)
		with self.assertRaises(frappe.PermissionError), as_user(BASE_USER):
			field_access.snapshot(PARENT, other.name, BASE_USER)

	def test_share_and_revoke(self):
		with self.assertRaises(frappe.PermissionError), as_user(NONE_USER):
			field_access.snapshot(PARENT, self.doc.name, NONE_USER)
		frappe.share.add(PARENT, self.doc.name, NONE_USER, read=1, flags={"ignore_share_permission": True})
		frappe.clear_cache(user=NONE_USER)
		shared = self._snap(NONE_USER)
		self.assertNotIn("secret_note", [f.fieldname for f in shared.fields])
		frappe.share.remove(PARENT, self.doc.name, NONE_USER, flags={"ignore_share_permission": True})
		frappe.clear_cache(user=NONE_USER)
		with self.assertRaises(frappe.PermissionError), as_user(NONE_USER):
			field_access.snapshot(PARENT, self.doc.name, NONE_USER)

	def test_role_removed_between_calls(self):
		self.assertTrue(self._snap(BASE_USER).fields)
		make_user(BASE_USER, ())
		frappe.clear_cache(user=BASE_USER)
		with self.assertRaises(frappe.PermissionError), as_user(BASE_USER):
			field_access.snapshot(PARENT, self.doc.name, BASE_USER)
		make_user(BASE_USER, (self.t["base"],))

	def test_user_must_match_session(self):
		with self.assertRaises(frappe.PermissionError):
			field_access.snapshot(PARENT, self.doc.name, BASE_USER)

	def test_password_and_blocked_fields_absent_everywhere(self):
		blk = frozenset({(PARENT, "blocked_field")})
		with patch.object(field_access, "blocks", autospec=True, return_value=blk):
			snap = self._snap(PRIV_USER)
			with as_user(PRIV_USER):
				readable = [f.fieldname for f in field_access.readable_fields(PARENT, PRIV_USER)]
			indexed = [p for p, _ in field_access.indexable_texts(self.doc)]
			allowed = field_access.chunk_still_allowed(_chunk("blocked_field"), blk, frozenset({"frappe"}))
		names = [f.fieldname for f in snap.fields]
		for bucket in (names, readable, indexed):
			self.assertNotIn("api_secret", bucket)
			self.assertNotIn("blocked_field", bucket)
		self.assertNotIn("pw-value", field_access.as_text(snap))
		self.assertFalse(allowed)

	def test_child_rows_capped_and_as_text(self):
		snap = self._snap(PRIV_USER)
		self.assertEqual(len(snap.tables[0].rows), MAX_CHILD_ROWS)
		self.assertTrue(snap.tables[0].truncated)
		text = field_access.as_text(snap)
		self.assertTrue(text.startswith(f"{PARENT} {self.doc.name}"))
		self.assertIn("Title: Hello", text)
		self.assertIn("- Description: row 0", text)

	def test_indexable_texts(self):
		paths = dict(field_access.indexable_texts(self.doc))
		self.assertEqual(paths["title"], "Hello")
		self.assertNotIn("secret_note", paths)
		self.assertNotIn("target", paths)
		self.assertEqual(paths["items.1.description"], "row 0")
		child_paths = [p for p in paths if p.startswith("items.")]
		self.assertEqual(len(child_paths), MAX_CHILD_ROWS)

	def test_chunk_still_allowed(self):
		none = frozenset()
		apps = frozenset({"frappe"})
		self.assertTrue(field_access.chunk_still_allowed(_chunk("title"), none, apps))
		self.assertFalse(field_access.chunk_still_allowed(_chunk("title", app="other"), none, apps))
		self.assertFalse(field_access.chunk_still_allowed(_chunk("secret_note"), none, apps))
		self.assertFalse(field_access.chunk_still_allowed(_chunk("gone"), none, apps))
		self.assertFalse(
			field_access.chunk_still_allowed(_chunk("title", doctype="No Such Type"), none, apps)
		)
		self.assertTrue(field_access.chunk_still_allowed(_chunk("_comment:x"), none, apps))
		self.assertTrue(field_access.chunk_still_allowed(_chunk("items.1.description"), none, apps))
		child_block = frozenset({("Fieldtest Item", "description")})
		self.assertFalse(field_access.chunk_still_allowed(_chunk("items.1.description"), child_block, apps))

	def test_blocks_reads_settings(self):
		row = frappe._dict(document_type="User", fieldname="email")
		settings = frappe._dict(field_blocks=[row])
		settings.get = lambda key, default=None: settings.__getitem__(key)
		with patch.object(field_access.frappe, "get_cached_doc", autospec=True, return_value=settings):
			self.assertEqual(field_access.blocks(), frozenset({("User", "email")}))
