"""Built-in read tools. Handlers load lazily by dotted path, so importing this module stays cheap."""

from __future__ import annotations

from compass_ai.constants import AGGREGATE_MAX_GROUPS, RAG_K_MAX, REPORT_MAX_ROWS, TOOL_RESULT_MAX_ROWS
from compass_ai.types import ToolSpec


def _spec(name: str, description: str, properties: dict, required: list[str], handler: str) -> ToolSpec:
	schema = {
		"type": "object",
		"properties": properties,
		"required": required,
		"additionalProperties": False,
	}
	return ToolSpec(
		name=name,
		description=description,
		parameters=schema,
		handler=handler,
		read_only=True,
		origin="compass",
		app="compass",
	)


_DOCTYPE = {"type": "string", "minLength": 1, "maxLength": 140}
_NAME = {"type": "string", "minLength": 1, "maxLength": 140}
_FILTERS = {"type": "object"}  # {"field": value} or {"field": [operator, value]}
_ROWS = {"type": "integer", "minimum": 1, "maximum": TOOL_RESULT_MAX_ROWS}

BUILTIN_TOOLS: tuple[ToolSpec, ...] = (
	_spec(
		"search_records",
		"Find documents of one DocType by filters, optional keyword and sorting. Returns at most 20 rows "
		"and says if more exist. The keyword only finds DocTypes that are enabled for global search.",
		{
			"doctype": _DOCTYPE,
			"text": {"type": "string", "maxLength": 200},
			"filters": _FILTERS,
			"fields": {"type": "array", "items": {"type": "string", "maxLength": 140}, "maxItems": 12},
			"sort_by": {"type": "string", "maxLength": 140},
			"sort_order": {"type": "string", "enum": ["asc", "desc"]},
			"limit": _ROWS,
		},
		["doctype"],
		"compass_ai.tools.records.search_records",
	),
	_spec(
		"get_record",
		"Read one document with the fields you may see, including child table rows.",
		{"doctype": _DOCTYPE, "name": _NAME},
		["doctype", "name"],
		"compass_ai.tools.records.get_record",
	),
	_spec(
		"count_records",
		"Count the documents of one DocType that match filters.",
		{"doctype": _DOCTYPE, "filters": _FILTERS},
		["doctype"],
		"compass_ai.tools.records.count_records",
	),
	_spec(
		"read_comments",
		"Read the latest comments on one document.",
		{"doctype": _DOCTYPE, "name": _NAME, "limit": _ROWS},
		["doctype", "name"],
		"compass_ai.tools.comments.read_comments",
	),
	_spec(
		"search_knowledge",
		"Search the indexed documents of enabled apps by meaning. Returns text excerpts with source "
		"numbers. Cite an excerpt as [n].",
		{
			"query": {"type": "string", "minLength": 1, "maxLength": 500},
			"k": {"type": "integer", "minimum": 1, "maximum": RAG_K_MAX},
			"doctype": {"type": "string", "maxLength": 140},
		},
		["query"],
		"compass_ai.tools.knowledge.search_knowledge",
	),
	_spec(
		"list_doctypes",
		"List the DocTypes you may read, with label, module and a short description. Filter by keyword "
		"or module. Use it to find the right DocType name instead of guessing one.",
		{
			"keyword": {"type": "string", "maxLength": 100},
			"module": {"type": "string", "maxLength": 100},
			"limit": _ROWS,
		},
		[],
		"compass_ai.tools.catalog.list_doctypes",
	),
	_spec(
		"describe_doctype",
		"Describe one DocType: the fields you may read (name, label, type, link target, select values, "
		"required), title and status field and child tables. Use the query word to find a field.",
		{"doctype": _DOCTYPE, "query": {"type": "string", "maxLength": 100}},
		["doctype"],
		"compass_ai.tools.catalog.describe_doctype",
	),
	_spec(
		"aggregate_records",
		"Count, sum, average, minimum or maximum over the documents of one DocType, computed by the "
		"database. Optional group_by field (at most 50 groups) and, for a date field, a period "
		"(day, week, month, year). Filters work as in search_records. Amounts in different currencies "
		"come as separate rows. The raw column holds the plain number.",
		{
			"doctype": _DOCTYPE,
			"function": {"type": "string", "enum": ["count", "sum", "avg", "min", "max"]},
			"field": {"type": "string", "maxLength": 140},
			"group_by": {"type": "string", "maxLength": 140},
			"period": {"type": "string", "enum": ["day", "week", "month", "year"]},
			"filters": _FILTERS,
			"limit": {"type": "integer", "minimum": 1, "maximum": AGGREGATE_MAX_GROUPS},
		},
		["doctype"],
		"compass_ai.tools.aggregate.aggregate_records",
	),
	_spec(
		"get_linked_documents",
		"List the documents that refer to one document (invoices of a customer, deliveries of an order). "
		"Returns DocType, name, title and status. Set linked_doctype to look at one DocType only.",
		{
			"doctype": _DOCTYPE,
			"name": _NAME,
			"linked_doctype": {"type": "string", "maxLength": 140},
			"limit": _ROWS,
		},
		["doctype", "name"],
		"compass_ai.tools.linked.get_linked_documents",
	),
	_spec(
		"get_activity",
		"Read the timeline of one document: creation, tracked changes (field, old and new value), "
		"comments and assignments, newest first.",
		{"doctype": _DOCTYPE, "name": _NAME, "limit": _ROWS},
		["doctype", "name"],
		"compass_ai.tools.activity.get_activity",
	),
	_spec(
		"get_my_work",
		"List the open ToDos and, if the site has tasks, the open tasks assigned to the user, "
		"ordered by due date. Marks overdue items.",
		{"limit": _ROWS},
		[],
		"compass_ai.tools.work.get_my_work",
	),
	_spec(
		"list_reports",
		"List the reports the user may run with run_report. Filter by keyword or module.",
		{
			"keyword": {"type": "string", "maxLength": 100},
			"module": {"type": "string", "maxLength": 100},
			"limit": _ROWS,
		},
		[],
		"compass_ai.tools.reports.list_reports",
	),
	_spec(
		"run_report",
		"Run one report from list_reports as the user. filters is an object of plain values (for "
		"example company, from_date, to_date as yyyy-mm-dd). Returns at most 50 rows and 12 columns "
		"as a text table and says if more exist.",
		{
			"report": {"type": "string", "minLength": 1, "maxLength": 140},
			"filters": _FILTERS,
			"limit": {"type": "integer", "minimum": 1, "maximum": REPORT_MAX_ROWS},
		},
		["report"],
		"compass_ai.tools.reports.run_report",
	),
	_spec(
		"load_skill",
		"Load the full text of one skill from the catalog. Use it when a skill matches the task.",
		{"name": _NAME},
		["name"],
		"compass_ai.tools.skill_tool.load_skill",
	),
)
