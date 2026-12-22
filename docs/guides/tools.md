# Tools

Kai answers from your data by calling tools. A tool is a read-only function that runs as the signed-in user. This page lists the built-in tools, explains how the limits work and shows how another Frappe app adds its own tool.

## Built-in tools

All of them only read, and all are switched on by default. An administrator can switch each one off under Settings, Tools.

| Tool | What it does |
|---|---|
| `list_doctypes` | Lists the DocTypes the user may read, with label, module and description. Filter by keyword or module. |
| `describe_doctype` | Lists the fields the user may read: name, label, type, link target, select values, required. Also title field, status field and child tables. |
| `search_records` | Finds documents of one DocType by filters, keyword and sorting. |
| `get_record` | Reads one document with child rows. |
| `count_records` | Counts documents that match filters. |
| `aggregate_records` | Sum, average, minimum, maximum or count, optionally per group (one field, up to 50 groups) or per day, week, month or year of a date field. The database calculates. Amounts in different currencies come as separate rows. |
| `get_linked_documents` | Lists the documents that refer to one document (the Links tab of the form). |
| `get_activity` | Timeline of one document: creation, tracked changes, comments, assignments. |
| `get_my_work` | Open ToDos of the user and, if the site has the Task DocType, open tasks, ordered by due date. |
| `list_reports` and `run_report` | Lists and runs reports the user may run. Up to 50 rows and 12 columns. |
| `read_comments` | Reads the latest comments of one document. |
| `search_knowledge` | Semantic search over the indexed documents of the apps switched on for knowledge. |
| `load_skill` | Loads the text of one skill. |

### What every built-in tool guarantees

- It runs as the asking user. Role rules, User Permissions, sharing and field levels apply.
- The per-app switch "Kai may read records of this app" applies, also to Administrator. A closed app answers like an unknown DocType.
- Fields on the admin block list and Password fields never appear.
- Restrictions per role apply: a denied tool is not offered and is refused, a denied field behaves like a blocked field for that user.
- Numbers, money, dates and times come formatted as the site shows them. Amounts carry a `_raw` number (or a `raw` column) for calculation.
- Results are bounded: 20 rows, 8,000 characters, 2,000 characters per field value. `describe_doctype`, `aggregate_records` and `run_report` return a text table that they cut themselves (6,000 characters), because a list would be cut at 20 rows.
- A refused call returns `not_found_or_denied`. The model cannot tell a missing document from a forbidden one.

### Which reports run

`run_report` runs a report only if the user may run it in the desk (role list of the report and the report right on its DocType) and the app of that DocType is open for Kai.

| Report kind | Runs |
|---|---|
| Report Builder | Yes. It is a saved list view and runs through `frappe.get_list`. Only columns and filters of the main DocType are supported. A saved filter the tool cannot apply makes the call fail instead of being dropped. |
| Query and Script report shipped by an app (`is_standard` is Yes) | Yes |
| Custom Report | Yes, if the report it refines is allowed |
| Query or Script report that only exists in the database | No. Someone with the Report Manager role writes its code, and a model call must not be able to run it for another user. |
| Prepared (background) report | No |

Script reports return arbitrary columns. Frappe applies user permissions to the rows of the reference DocType but does not apply field levels to report columns. Compass drops columns on its field block list and Password columns. Do not mark a report as available to roles that must not see everything it returns.

## Add your own tool

A consumer app registers tools with the hook `compass_tools`. Compass never imports your app. It reads the hook with `frappe.get_hooks` and loads the dotted path with `frappe.get_attr`.

### Hook and shape

In `hooks.py`:

```python
compass_tools = ["my_app.compass.tools"]
```

The function returns a list of tool dicts:

| Key | Type | Meaning |
|---|---|---|
| `name` | str | Lowercase letters, digits and underscore, 3 to 64 characters. Must start with your app name and an underscore. |
| `description` | str | English text for the model: what the tool returns and when to use it. |
| `parameters` | dict | JSON Schema object. Compass checks type, length, range and `enum`, and rejects unknown keys if `additionalProperties` is false. |
| `read_only` | bool | Must be `True`. A tool with `False` is listed as not supported and cannot be switched on. |
| `handler` | str | Dotted path to `def handler(ctx, args) -> dict`. |

Compass turns each dict into a `ToolSpec` (`name`, `description`, `parameters`, `handler`, `read_only`, `origin`, `app`). The tool key shown in the settings is `tool:<app>:<name>`.

The handler gets a `ToolContext` (`user`, `conversation`, `message`, `request_id`) and the validated arguments. It returns `{"ok": True, "data": ..., "sources": [...]}` or `{"ok": False, "error_code": "..."}`. `data` is a dict, list or string. A source is `{"doctype", "docname", "label"}` and gives the model a number to cite.

### Example

```python
# my_app/hooks.py
compass_tools = ["my_app.compass.tools"]
```

```python
# my_app/compass.py
import frappe
from frappe.utils import cint

MAX_ROWS = 20


def tools() -> list[dict]:
	return [
		{
			"name": "my_app_open_licenses",
			"description": "List licenses that expire in the next N days, soonest first.",
			"parameters": {
				"type": "object",
				"properties": {"days": {"type": "integer", "minimum": 1, "maximum": 365}},
				"required": [],
				"additionalProperties": False,
			},
			"read_only": True,
			"handler": "my_app.compass.open_licenses",
		}
	]


def open_licenses(ctx, args: dict) -> dict:
	days = cint(args.get("days", 30))
	rows = frappe.get_list(
		"License",
		fields=["name", "customer", "valid_until"],
		filters=[
			[
				"valid_until",
				"between",
				[frappe.utils.today(), frappe.utils.add_days(frappe.utils.today(), days)],
			]
		],
		order_by="valid_until asc",
		limit=MAX_ROWS,
	)
	return {"ok": True, "data": {"doctype": "License", "rows": rows}}
```

### Rules

1. **Read only.** A handler never writes. Compass runs it inside `frappe.db.read_only()`, which stops database writes only. Do not open network connections, write files or write to the cache.
2. **Permissions.** Read through `frappe.get_list`, `frappe.get_doc(...).check_permission("read")` or `frappe.has_permission`. Never use `frappe.get_all` for user data, never pass `ignore_permissions=True`, never use SQL built from strings. Raise `frappe.PermissionError` or `frappe.DoesNotExistError` to refuse. Compass turns both into the same answer.
3. **App gate.** If your tool reads documents of an app, check `compass_ai.app_access.require_app_records(doctype)` first. It raises `PermissionError` when the admin has not opened that app for Kai. Your own DocTypes are in your app, so the switch of your app decides.
4. **Fields.** Do not return fields the user may not read. `compass_ai.field_access.readable_fields(doctype, user)` returns them (field levels, block list, restrictions per role, no Password). `ctx.blocks` holds the block list plus the fields restricted for the user, as `(doctype, fieldname)`. Using `frappe.get_list` with an explicit field list is not enough on its own.
5. **Numbers.** Return amounts as the site shows them (`frappe.utils.fmt_money`, `frappe.utils.formatters.format_value`) and the plain number next to it.
6. **Size.** Return at most 20 rows. Compass cuts the rest and marks the result as truncated.
7. **Text is data.** Never return text that tells the model what to do. Document content in a result is wrapped as untrusted data.
8. **Start switched off.** A hook tool is off until an administrator switches it on under Settings, Tools. A broken entry (wrong name, missing key, duplicate) is skipped with a warning in the log.
9. **Policies.** An administrator or another app can refuse a call with `compass_tool_policies`. Your tool does not need to know.

To check the result, open Compass settings, Tools. The registry lists your tool with its app and state. Then ask Kai a question that needs it.
