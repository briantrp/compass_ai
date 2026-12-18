from __future__ import annotations

import frappe

from compass_ai.tests.tool_fixtures import ITEM, USER_A, USER_B, USER_C

from .test_tool_records import ToolCase, run


def _comment(doc: str, content: str, ctype: str = "Comment", owner: str = USER_A) -> None:
	c = frappe.get_doc(
		{
			"doctype": "Comment",
			"comment_type": ctype,
			"reference_doctype": ITEM,
			"reference_name": doc,
			"content": content,
		}
	)
	c.insert(ignore_permissions=True)
	# insert stamps the session user as owner
	frappe.db.set_value("Comment", c.name, "owner", owner)
	frappe.db.commit()


class TestReadComments(ToolCase):
	def test_limits_html_type_and_author(self):
		for i in range(22):
			_comment(self.p1_item, f"<p>note {i}</p>")
		_comment(self.p1_item, "y" * 1500)
		_comment(self.p1_item, "an info line", ctype="Info")
		r, ctx = run(USER_A, "read_comments", {"doctype": ITEM, "name": self.p1_item})
		self.assertTrue(r.ok)
		rows = r.data["comments"]
		self.assertEqual(len(rows), 20)
		self.assertTrue(all("<" not in c["content"] for c in rows))
		self.assertTrue(all(len(c["content"]) <= 1000 for c in rows))
		self.assertNotIn("an info line", str(r.data))
		self.assertEqual(rows[0]["author"], frappe.utils.get_fullname(USER_A))
		self.assertNotIn("@", rows[0]["author"])
		self.assertEqual(len(ctx.sources.as_list()), 1)
		r, _ = run(USER_A, "read_comments", {"doctype": ITEM, "name": self.p1_item, "limit": 3})
		self.assertEqual(len(r.data["comments"]), 3)

	def test_no_read_right_gives_no_comment(self):
		_comment(self.p2_item, "secret remark")
		for user in (USER_B, USER_C):
			r, ctx = run(user, "read_comments", {"doctype": ITEM, "name": self.p2_item})
			self.assertEqual((r.ok, r.error_code), (False, "not_found_or_denied"))
			self.assertNotIn("secret remark", str(r))
			self.assertEqual(ctx.sources.as_list(), ())
		missing, _ = run(USER_B, "read_comments", {"doctype": ITEM, "name": "nope"})
		denied, _ = run(USER_B, "read_comments", {"doctype": ITEM, "name": self.p2_item})
		self.assertEqual(missing, denied)
