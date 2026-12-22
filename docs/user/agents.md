# Scheduled agents

An agent is a set of instructions that Compass runs on a schedule, hourly, daily or weekly. It runs as the user who created it, with that user's permissions.

## Who can use it

- Creating, changing and running agents needs the roles `Compass User` and `Compass Agent Builder`.
- Only the owner sees an agent and its runs.
- AI must be on in the Compass settings.

A new agent is switched off. It does not run on its own until its owner switches it on. "Run now" also works while it is off, so that you can try it first.

## A run

The agent gets your instructions and the tools you selected, limited to what an administrator enabled and what you may use. The limits of the chat apply: steps per answer, tool calls and the daily token limit.

A tool that changes data creates a proposal and changes nothing. The run shows `waiting_approval` until you approve or reject every proposal. Proposals expire after 7 days. While a run is queued, running or waiting, the agent does not start another one.

Compass switches an agent off if its owner is disabled or loses one of the two roles. The agent shows the reason.

Runs are deleted after the retention time of the Compass settings.

## Status events

For developers: Compass sends the realtime event `compass_ai:agent_run` when a run is queued and each time its status changes. Only the owner of the run receives it. It is sent after the change is saved. The Compass pages do not use it yet, they ask for the status at intervals.

```json
{"run": "a1b2c3d4e5", "agent": "f6g7h8i9j0", "status": "failed", "error": "timeout"}
```

- `run` and `agent` are the names of the `Compass Agent Run` and the `Compass Agent`.
- `status` is `queued`, `running`, `waiting_approval`, `done` or `failed`.
- `error` is a short code, for example `timeout`, `limit_reached`, `role_lost` or `interrupted`. It is empty if there was no error. A run that waits for approval can carry a code: it becomes `failed` when its proposals are decided.

The event holds no title, instructions or result. Read those with `compass_ai.api.agents.get_run`. Events can be lost while a browser is offline, so read the status again after a reconnect.

## What goes to the AI provider

The instructions and the results of the tool calls, the same as in the chat. See [Data and privacy](data-and-privacy.md).

## Example: payment reminders

This is an example to copy. Compass does not install or enable it. It needs ERPNext (for Sales Invoice), record access switched on for ERPNext, and write actions switched on.

- Title: Payment reminders
- Schedule: weekly
- Tools: `search_records`, `get_record`, `read_comments`, `add_comment`
- Instructions:

```text
Find submitted sales invoices that are overdue and still have an outstanding amount.
For each one, read its comments. Skip the invoice if a reminder comment was added in the last 14 days.
For the others, propose one comment on the invoice with a short, polite reminder text: invoice number,
due date and outstanding amount. Handle at most 4 invoices per run, the oldest first.
End with a list of the invoices you found and what you proposed.
```

Approving a proposal adds the comment to the invoice. Compass does not send email: you send the reminder yourself.
