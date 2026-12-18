"""Comments and text attachments of a document as extra index text (system context, no user)."""

from __future__ import annotations

from collections.abc import Iterator

import frappe

from compass_ai.field_rules import clean_value

ATTACHMENT_EXTENSIONS = (".txt", ".md", ".csv")
ATTACHMENT_MAX_BYTES = 200 * 1024
MAX_COMMENTS_PER_DOC = 100


def comment_texts(doctype: str, name: str) -> Iterator[tuple[str, str]]:
	c = frappe.qb.DocType("Comment")
	rows = (
		frappe.qb.from_(c)
		.select(c.name, c.content)
		.where((c.reference_doctype == doctype) & (c.reference_name == name) & (c.comment_type == "Comment"))
		.orderby(c.creation)
		.limit(MAX_COMMENTS_PER_DOC)
		.run()
	)
	for comment_name, content in rows:
		text = clean_value(content, "Text Editor", None)
		if text:
			yield f"_comment:{comment_name}", text


def file_texts(doctype: str, name: str) -> Iterator[tuple[str, str]]:
	f = frappe.qb.DocType("File")
	rows = (
		frappe.qb.from_(f)
		.select(f.name, f.file_name, f.file_size)
		.where((f.attached_to_doctype == doctype) & (f.attached_to_name == name) & (f.is_folder == 0))
		.limit(MAX_COMMENTS_PER_DOC)
		.run()
	)
	for file_name, display_name, size in rows:
		if not (display_name or "").lower().endswith(ATTACHMENT_EXTENSIONS):
			continue
		if int(size or 0) > ATTACHMENT_MAX_BYTES:
			continue
		try:
			raw = frappe.get_doc("File", file_name).get_content()
		except Exception:  # missing or unreadable file: skip this one, the document still indexes
			frappe.logger("compass_ai").warning("attachment unreadable doctype=%s", doctype)
			continue
		if isinstance(raw, bytes):
			if len(raw) > ATTACHMENT_MAX_BYTES:
				continue
			raw = raw.decode("utf-8", errors="replace")
		text = (raw or "").strip()
		if text:
			yield f"_file:{file_name}", text
