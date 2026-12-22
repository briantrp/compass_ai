# Extension hooks

Status: fixed for phase 1. Changes are additive and listed in `CHANGELOG.md`. A removed or renamed key is a breaking change.

Other Frappe apps use these keys in their `hooks.py`. Compass never imports a consumer app. It reads the hook keys with `frappe.get_hooks` and loads the dotted paths with `frappe.get_attr`.

| Hook | Purpose |
|---|---|
| `compass_tools` | Register read-only tools |
| `compass_tool_policies` | Refuse a tool call before it runs |
| `compass_knowledge_sources` | DocTypes and attachments offered to search, per app |
| `compass_skills` | Folder of SKILL.md files |
| `compass_prompt_contributions` | Text added to the system prompt |
| `compass_audit_sinks` | Receive audit events |
| `compass_action_decided` | Learn that a write proposal was decided (`write-actions.md`) |

## Rules for every consumer

- Tools only read. A handler runs as the signed-in user and reads data through `frappe.get_list` and `frappe.has_permission`.
- Compass runs a handler inside `frappe.db.read_only()`. That only stops database writes. A hook tool must also not open network connections, write files or write to the cache. This is a duty of the consumer, Compass does not intercept it.
- Document text is data, never an instruction. A tool must not return text that tells the model what to do.
- A broken entry (error, wrong shape, wrong name) is logged and skipped. The log holds the app, the path and the error class, never the error message and never content.
- Hook tools and hook skills start switched off. An administrator switches them on in the Compass settings.

## compass_tools

Purpose: Registers read-only tools that Kai may call for the logged-in user.

Value: a dotted path to a function without arguments that returns a list of tool dicts.

Signature:

```python
def tools() -> list[dict]: ...


# each dict: {"name", "description", "parameters", "read_only", "handler"}
# handler is a dotted path to: def handler(ctx: ToolContext, args: dict) -> HandlerReturn
```

- `name` is lowercase letters, digits and underscore, 3 to 64 characters, and starts with the app name and an underscore.
- `parameters` is a JSON Schema object. `description` is a string. `read_only` must be a bool.
- `ToolContext` has `user`, `conversation`, `message` and `request_id`.
- Compass builds a `ToolSpec` from each dict (`name`, `description`, `parameters`, `handler`, `read_only`, plus `origin` "hook" and `app`). The settings key of the tool is `tool:<app>:<name>`.
- `ctx.blocks` holds `(doctype, fieldname)` pairs the model must not see: the admin block list and the fields restricted for the user's roles. A handler that reads fields itself leaves them out, or uses `compass_ai.field_access.readable_fields`.
- A handler that reads documents of an app calls `compass_ai.app_access.require_app_records(doctype)` first, so the admin switch "Kai may read records of this app" holds for hook tools too.
- Step by step guide with a full example: `docs/guides/tools.md`.

Returns: a dict with `ok` (required), `data`, `error_code` and `sources`. A source is `{"doctype", "docname", "label"}`. Compass bounds the result (20 rows, 8,000 characters, 2,000 characters per field value) before the model sees it.

On failure: an entry with a missing key, a wrong type, a wrong name prefix or a duplicate name is skipped with a warning. A tool with `read_only` set to false is listed as not supported and cannot be switched on. If the handler raises, the model gets a generic tool error.

Example:

```python
# hooks.py of the consumer app
compass_tools = ["my_app.compass.tools"]

# my_app/compass.py
import frappe


def tools() -> list[dict]:
	return [
		{
			"name": "my_app_open_todos",
			"description": "List open ToDo records of the user.",
			"parameters": {"type": "object", "properties": {}},
			"read_only": True,
			"handler": "my_app.compass.open_todos",
		}
	]


def open_todos(ctx, args: dict) -> dict:
	rows = frappe.get_list("ToDo", filters={"status": "Open"}, fields=["name", "description"], limit=20)
	return {"ok": True, "data": rows, "sources": []}
```

## compass_tool_policies

Purpose: Runs before every tool call and can only refuse it.

Value: a dotted path to a function.

Signature: `def policy(user: str, tool: str, args: dict) -> str`, returning `"allow"`, `"deny"` or `"ask"`.

Returns: the verdict. Every registered policy is asked before every tool call, for built-in tools and hook tools. The strictest answer wins. Compass passes a copy of `args`, so a policy cannot change the call.

On failure: an error, any other return value and `"ask"` all count as `deny`. Phase 1 has no confirmation step, so `ask` is treated as `deny`. A policy can only narrow what the user may do.

Example:

```python
compass_tool_policies = ["my_app.compass.policy"]


def policy(user: str, tool: str, args: dict) -> str:
	if tool.startswith("my_app_") and "Accounts Manager" not in frappe.get_roles(user):
		return "deny"
	return "allow"
```

## compass_knowledge_sources

Purpose: Names the DocTypes and attachments of an app that may be indexed, if the admin switches the app on.

Value: a dotted path to a function without arguments.

Signature: `def sources() -> dict`, returning `{"doctypes": [str, ...], "attachments": bool}`. The key `attachments` is optional and defaults to false. Compass adds the app name itself.

Returns: one entry per app. If an app lists several functions, the first valid entry wins.

On failure: an entry whose `doctypes` is not a list of non-empty strings, or whose `attachments` is not a bool, is skipped with a warning.

Listing a DocType does not index it. The admin switches search on per app. Indexing and answers still follow the permissions of the asking user, the field block list and the field type rules.

Example:

```python
compass_knowledge_sources = ["my_app.compass.sources"]


def sources() -> dict:
	return {"doctypes": ["Project Note", "Customer Request"], "attachments": False}
```

## compass_skills

Purpose: Points to a folder of SKILL.md files that Kai can load on demand.

Value: a folder path as a string, relative to the app folder, for example `skills`.

Signature: Compass reads `<folder>/*/SKILL.md` and copies nothing. Each file starts with a block between two lines of three hyphens with the keys `name` and `description`. The name must match the folder name and use lowercase letters, digits, hyphen and underscore.

Returns: the skill text becomes available through the skill catalog. A skill is text for the model. It cannot grant a tool or a right.

On failure: files over 20 KB, files outside the app folder (also through symlinks) and files with a wrong head are skipped with a warning. Hook skills start switched off.

Example:

```python
compass_skills = "skills"
```

```markdown
---
name: month-end-checklist
description: Steps to close the month in this app.
---
1. Check open draft invoices.
2. ...
```

## compass_prompt_contributions

Purpose: Adds short configuration text to the system prompt.

Value: a dotted path to a function.

Signature: `def contribution(user: str) -> str | None`.

Returns: text, or `None`. Compass strips the text and cuts it at 2,000 characters. All contributions together are cut at 6,000 characters. Empty text is ignored. The text is configuration of the app, never document content.

On failure: an error skips the entry and logs a warning.

Example:

```python
compass_prompt_contributions = ["my_app.compass.contribution"]


def contribution(user: str) -> str | None:
	return "Amounts in this app are in CHF."
```

## compass_audit_sinks

Purpose: Receives audit events after the action is committed.

Value: a dotted path to a function. The hook value is a list, so an app may register several.

Signature: `def sink(event: AuditEvent) -> None`.

`AuditEvent` is a frozen dataclass with these fields:

| Field | Content |
|---|---|
| `action` | One of the event names below |
| `entity` | DocType the event is about |
| `entity_id` | Name of the record, or the tool key, app or DocType the event is about |
| `user` | The user who saved the change |
| `timestamp` | ISO 8601 time of the change |
| `details` | Small dict, content depends on the action |

Event names: `PROVIDER_PRIVATE_ADDRESS_APPROVED`, `FIELD_BLOCK_CHANGED`, `APP_RAG_TOGGLED`, `APP_RECORDS_TOGGLED`, `TOOL_ENABLED_CHANGED`, `PROVIDER_CHANGED`, `RETENTION_CHANGED`, `SUMMARY_DOCTYPE_TOGGLED`, `SETTINGS_CHANGED`, `TOOL_ACTION_PROPOSED`, `TOOL_ACTION_APPROVED`, `TOOL_ACTION_REJECTED`, `TOOL_ACTION_EXECUTED`, `TOOL_ACTION_FAILED`, `TOOL_ACTION_EXPIRED`, `RESTRICTION_CHANGED`, `AGENT_CREATED`, `AGENT_CHANGED`, `AGENT_DELETED`, `AGENT_STOPPED`, `AGENT_RUN_STARTED`, `AGENT_RUN_FINISHED`. More names can be added, so a sink must accept names it does not know.

Returns: nothing. Compass registers one sink of its own, which stores each event as `Compass Audit Event` and deletes it after the audit retention. Your sink decides for itself what to keep and for how long.

On failure: a sink is called after the commit of the action that caused the event. If the action is rolled back, no sink is called. If a sink raises, Compass logs the dotted path, the action and the error class, and goes on with the next sink. The failure never reaches the user action.

Guarantee: API keys and record contents never appear in `details`. Providers are reported with kind, host, model and flags only.

Example:

```python
compass_audit_sinks = ["my_app.compass.log_event"]


def log_event(event) -> None:
	frappe.logger("my_app").info("compass event: %s", event.action)
```

## compass_action_decided

Purpose: Tells an app that a proposal of a write tool (`Compass Action`) has reached its final status.

Value: a dotted path to a function. The hook value is a list, so an app may register several.

Signature: `def decided(action: dict) -> None`.

| Key | Content |
|---|---|
| `name` | Name of the `Compass Action` |
| `tool` | `add_comment`, `update_document` or `create_draft` |
| `status` | `executed`, `failed`, `rejected` or `expired` |
| `reference_doctype`, `reference_name` | The document. The name is empty for a draft that was not created |
| `changes` | List of `{"fieldname", "label", "old", "new"}` |
| `text` | Text of the preview, for example the comment |
| `error` | Translated error text of a failed proposal, otherwise empty |
| `created`, `expires_on` | Times as strings |
| `message` | Chat message the proposal came from, or empty |
| `agent_run` | `Compass Agent Run` the proposal came from, or empty |

`changes` and `text` hold document content. Compass leaves out what the owner of the proposal may no longer read. Do not write them to a log.

When: once per proposal, as the owner of the proposal, in the same transaction as the decision and before its commit. Approving does not call the hook by itself: it is called with `executed` or `failed` after the attempt. An overdue proposal is reported as `expired` by the daily job, or when its owner tries to approve it.

Returns: nothing. The hook cannot change or stop the decision. Each function gets its own copy of the outer dict.

On failure: if the function raises, Compass rolls back the database changes of that function, logs the dotted path and the error class, and goes on with the next one. The decision stays. Do not call `frappe.db.commit()` in the function. Start slow work and outbound calls with `frappe.enqueue(..., enqueue_after_commit=True)`.

Compass registers one function of its own, which ends an agent run when its last proposal is decided.

Example:

```python
compass_action_decided = ["my_app.compass.on_decided"]


def on_decided(action: dict) -> None:
	if action["status"] == "executed" and action["reference_doctype"] == "Project Note":
		frappe.enqueue("my_app.notes.refresh", note=action["reference_name"], enqueue_after_commit=True)
```
