---
name: compass-frappe-rules
description: Detailed Frappe framework and Python rules for Compass for Frappe (permissions, queries, whitelisting, hooks, DocTypes, patches, fixtures, realtime, jobs, i18n, tests, versioning). Read before writing or reviewing Frappe code in this repo.
---

# Frappe rules (detail)

Rules marked **[FAC]** come from the Frappe Assistant Core project docs (AGENTS.md as read on 2026-12-18). Others come from general Frappe practice and should be checked against the current Frappe docs when in doubt.

## Permissions

- Acting for a user: `frappe.get_list(...)` (applies permission and User Permission rules) **[FAC]**. `frappe.get_all` ignores them.
- Single document: `frappe.get_doc(...)` then `doc.check_permission("read")`; or `frappe.has_permission(doctype, ptype, doc=name)`.
- Filters, `fields` and `order_by` that come from a user or a model must be validated: fields above the user's permlevel are refused, not silently dropped.
- Submitted documents (`docstatus == 1`): no write or delete through tools.
- Role check for "is this user X": query `Has Role` directly. `frappe.get_roles("Administrator")` returns every role.
- A background job or realtime handler must set the user explicitly (`frappe.set_user`) and restore it.

## Queries

- `frappe.qb` or bound parameters (`frappe.db.sql(query, values)`). Never f-strings or `.format`. Raw SQL bypasses User Permissions **[FAC]**.
- Vector search is the one place for hand-written SQL. Bind the vector and k as parameters, filter hits per user afterwards, and never trust the DB's row count as a permission check.
- Identifiers (table, column) come from fixed lists, never from input.

## Whitelisted methods

- `@frappe.whitelist(methods=["POST"])` for anything that changes state; `allow_guest=False` always unless a plan says otherwise.
- First lines: validate arguments, check permission, rate limit if it costs money (`frappe.rate_limiter.rate_limit`).
- Return plain JSON. No Document objects. No secrets.
- Name the endpoint path in the plan (`compass_ai.api.<module>.<fn>`).

## DocTypes

- Settings in a Single DocType. Secrets in `Password` fields; read with `get_password`.
- Controller logic stays small: validate, then call plain functions in `services/`.
- Permissions defined per DocType with the least roles needed. Our roles: `Compass User`, `Compass Admin`.
- Child tables are named `<Parent> <Thing>`.
- Naming series explicit. Track changes on admin DocTypes.

## Hooks

- `doc_events` handlers are cheap: enqueue, do not compute. Wrap in try/except that logs, so a failing index never blocks a save.
- Extension hooks other apps may use are documented in `docs/architecture/extension-hooks.md` and versioned. Changing one is a `compass-change`.
- Scheduler jobs are idempotent and bounded.

## Jobs and realtime

- `frappe.enqueue(..., queue="default", job_id=..., deduplicate=True)` for repeated work.
- Streaming: publish to one user with `frappe.publish_realtime(event, message, user=user, after_commit=False)`. Batch small events (tens of ms). Never put secrets in events.
- Always send a final `done` or `error` event; the client has a timeout.

## Install, migrate, patches

- `after_install` and `after_migrate` are idempotent and cheap.
- Optional capabilities (vector table, embedding model) are detected, not assumed. Absence disables the feature and shows why.
- Patches: `patches/vX_Y_Z/<name>.py`, listed in `patches.txt`, safe to run twice, no `commit` unless needed and explained.
- Fixtures: filtered by name list, our own Custom Fields only. A missing optional DocType breaks the import of that whole file, so keep optional ones in separate files.

## i18n

- `_("text")` in Python, `__("text")` in JS. No string concatenation for sentences; use placeholders.
- Keep `compass_ai/locale/de.po`, `fr.po`, `it.po` and the template `main.pot`. English is the source.

## Versioning

- Declare `[tool.bench.frappe-dependencies]` and `required_apps` (`erpnext` only if needed; the core should not require ERPNext).
- Test against Frappe version-16 (Python 3.14, Node 24 as of 2026-12). Other versions only after a plan says so.
- `__version__` in the package `__init__.py`.

## Python style (ruff, see `ruff.toml`)

- Tabs, line length 110, `F E W I UP B S C4` rules.
- Dataclasses or `TypedDict` for structured results. No dicts-with-magic-keys passed across modules.
- Raise typed exceptions inside services, translate to `frappe.throw` at the edge.
- Log with `frappe.logger("compass_ai")`; never log prompts or keys at info level.

## Tests

- Frappe test base classes, run with `bench run-tests`. Not plain pytest **[FAC]**.
- Never enable or disable plugins or settings globally inside a test without restoring them **[FAC]**.
- `unittest.mock.patch(..., autospec=True)`.
- Two-user permission tests: create two users with different roles/User Permissions and assert the difference.
- No real provider calls. Record a small fixture of a streamed reply for the SSE parser.
