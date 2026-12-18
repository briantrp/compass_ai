"""read_comments: the latest plain comments of one document the user may read."""

from __future__ import annotations

from typing import Final

import frappe
from frappe.core.doctype.comment.comment import get_document_comments
from frappe.utils import get_fullname, strip_html_tags

from compass_ai.constants import TOOL_RESULT_MAX_ROWS
from compass_ai.tools.records import open_doctype
from compass_ai.types import HandlerReturn, ToolContext

COMMENT_MAX_CHARS: Final = 1_000


def read_comments(ctx: ToolContext, args: dict) -> HandlerReturn:
	doctype, name = args["doctype"], args["name"]
	meta, _fmetas = open_doctype(doctype, ctx.user)
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	# get_document_comments reads with get_all: allowed because read on the document was just checked
	rows = get_document_comments(
		doctype,
		name,
		fields=["name", "owner", "creation", "content"],
		comment_types=["Comment"],
		user=ctx.user,
		limit=args.get("limit", TOOL_RESULT_MAX_ROWS),
		order_by="creation desc",
	)
	comments = [
		{
			"author": get_fullname(r.owner),
			"creation": str(r.creation),
			"content": strip_html_tags(r.content or "")[:COMMENT_MAX_CHARS],
		}
		for r in rows
	]
	# the label is the name: get_title() could read a field the user may not see
	ref = ctx.sources.add(doctype, doc.name, doc.name)
	data = {"doctype": doctype, "name": doc.name, "comments": comments}
	if ref:
		data["source_n"] = ref.n
	return {
		"ok": True,
		"data": data,
		"sources": [{"doctype": doctype, "docname": doc.name, "label": doc.name}],
	}
