# Write actions: API and events

Three tools change data: `add_comment`, `update_document` and `create_draft`. A call to one of them
writes nothing. It creates a `Compass Action` that its owner approves, edits or rejects. The tools are
offered only while Compass is enabled and `Allow write actions` is on (off after install). Apps cannot
register tools that change data.

## The action

```json
{
  "name": "3f0c9d1a2b",
  "tool": "update_document",
  "status": "pending",
  "reference_doctype": "ToDo",
  "reference_name": "a1b2c3",
  "changes": [{"fieldname": "priority", "label": "Priority", "old": "Low", "new": "High", "fieldtype": "Select"}],
  "text": "",
  "error": "",
  "created": "2026-01-05 10:00:00.000000",
  "expires_on": "2026-01-12 10:00:00.000000",
  "message": "chat message that proposed it",
  "agent_run": ""
}
```

- `status`: `pending`, `approved`, `rejected`, `executed`, `failed`, `expired`.
- `text` holds the comment of `add_comment`; `changes` is empty then.
- `reference_name` is empty for `create_draft` until it is executed.
- Values are plain: rich text fields show the text, which is stored escaped. `changes` and `text` are
  empty if the owner may no longer read the document.

## Endpoints (`compass_ai.api.actions`)

All need a cookie session and the role `Compass User`, and only serve the owner of the action.

| Method | Arguments | Returns |
|---|---|---|
| `list_actions` (GET) | `conversation`, `agent_run`, `status`, all optional | up to 100 actions, newest first |
| `get_action` (GET) | `name` | action |
| `approve` (POST) | `name`, `payload` optional | action |
| `reject` (POST) | `name` | action |

`payload` holds edited values: `{"text": "..."}`, `{"changes": {...}}` or `{"values": {...}}`, matching
the tool. It can change values and leave fields out. It cannot add fields or change the target. Numbers
may be sent as text. An invalid edit raises an error and the action stays pending.

A check that fails at approval (tool off, restriction, permission, changed document) does not raise: the
returned action has `status` `failed` and a translated `error`. Pending actions expire after 7 days.

## Realtime event

The chat publishes on `compass_chat`, to the owner only, between `tool_start` and the next event of the
answer:

```json
{"type": "action", "conversation": "...", "message": "...", "seq": 7, "call_id": "call_1", "action": {}}
```

`action` is the object above. The entry of the call in `tool_calls` of the stored message holds
`"action": "<name>"`, so a reloaded chat can fetch it with `get_action`.

## Hook `compass_action_decided`

A list of dotted paths to `def handler(action: dict) -> None`. Called after `executed`, `failed`,
`rejected` and `expired`, as the owner, in the same transaction. An exception is logged and its database
changes are undone; the decision stays.

## New drafts

`create_draft` accepts child table rows (at most 20 per table) and Dynamic Link fields together with their
type field. Before a proposal is stored, the draft is rehearsed (`actions/rehearsal.py`), so that the model learns in
time that a field is missing. It checks the links, runs `before_insert`, `before_validate`, `validate` and
`before_save` of the controller and then the mandatory check. If the draft would not save, no proposal is
made and the model gets the names of required fields, table columns included, that are empty, not the
message of the controller.

Nobody has approved anything at this point, so the rehearsal keeps nothing (`actions/sandbox.py`):

- Hooks of apps (`doc_events`), notifications, webhooks and server scripts do not run.
- Database changes are rolled back to a savepoint. `commit` and `rollback` of a controller do nothing.
- Jobs waiting for the commit, realtime events and commit callbacks are dropped. Mail is muted.

What it cannot stop: a controller that itself calls another system, enqueues a job without waiting for the
commit, sends a raw `COMMIT` or writes to the cache. A controller that saves other documents also runs their
hooks and notifications, and their calls to other systems happen. Because hooks do not run, the rehearsal
can refuse a draft in which a hook of an app would have filled a required field.

## Not supported

Changing child table rows or Dynamic Link fields of an existing document, changing the type field of a
filled Dynamic Link, attachment fields, submit, cancel,
delete, sending email, and resuming the model after a decision. DocTypes of the Frappe modules Core, Custom, Email, Integrations,
Automation and Workflow are refused unless the DocType was made on the site. Comments are allowed on
submitted documents; field changes are not.
