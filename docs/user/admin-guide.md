# Administrator guide

Build state: there is no release yet and there has been no security review. The audit log, redaction, write tools with approval, restrictions and agents are new. Their pages have not been checked in a browser yet. Try them on a test site first.

The settings pages are under `/compass/settings`. Most settings are also available in the Desk as the DocTypes `Compass Settings` and `Compass Provider`.

## Requirements

- Frappe v16.
- For search over documents (RAG): MariaDB 11.7 or newer with the `VECTOR` type. Without it Compass still works, but the chat answers without search over documents.
- A language model endpoint that speaks the OpenAI-compatible API. Self-hosted endpoints work.

## Install

```
bench get-app <repository url>
bench --site <site> install-app compass_ai
bench build --app compass_ai
bench --site <site> migrate
```

## Roles

Installation creates three roles: `Compass User`, `Compass Admin` and `Compass Agent Builder`. They are not assigned to anyone automatically, because data goes to an external provider. Assign them yourself.

The Frappe user `Administrator` passes every permission check in Frappe. Compass does not change that.

## First setup

1. Create a `Compass Provider` for the chat model: name, kind, base URL, model, API key. Optionally add prices per million tokens for the cost view. Create a second one for embeddings if you want search.
2. Test the connection. Compass stores the result on the provider.
3. In `Compass Settings`, choose the chat provider and the embedding provider, then switch on `Enabled`.

AI stays off until `Enabled` is set. A provider without a successful test is not used.

## Private addresses

A provider on a private network address (for example a model server in your own network) is refused by default. An administrator approves the address per provider. The approval covers one address and lapses when the address changes. Link-local addresses (169.254.0.0/16), including cloud metadata, are never allowed.

## Search over documents (RAG)

Compass reads the installed apps and lists them in `Compass Settings`. Switch search on per app. Indexing and answers follow the permissions of the asking user. If you change the embedding provider or model, the index needs a rebuild. The page Apps and knowledge shows this and asks you to confirm the rebuild.

## Blocked fields

Some fields are closed without any setting:

- Password fields and all field types outside an allow list.
- Hidden, virtual and masked fields. A field masked for some roles is closed to the model for exactly those users, and is never indexed.
- Fields above the user's permission level (`permlevel`). Only level 0 goes into the index.

In addition, you can block single fields of a DocType for all users. For a child table row, name the child DocType. To close a whole table, name the table field of the parent.

These rules apply to the fields of a record, a list, a filter and the index. Reports and amounts work differently:

- Query and Script reports on a DocType with a blocked field (in the DocType or one of its child tables) do not run, for any user. They can compute or rename any column. Report Builder reports run without the field.
- In reports on other DocTypes, every column with the same field name as a blocked field is dropped, even if it comes from another DocType. A column with a different name is not recognised.
- Query and Script reports do not apply permission levels, hidden or masked to their columns. Frappe behaves the same in the desk. Set the roles of such a report accordingly, or block the field.
- A sum, average, minimum or maximum of an amount is refused if its currency field is blocked. Single amounts appear without a currency symbol if no other readable currency of the document applies.

## Restrictions per role

Under Settings, Restrictions (DocType `Compass Restriction`) you take something away from a role. A rule never grants anything. Each rule names one role and one of these:

| Rule | Effect for users with the role |
|---|---|
| Tool | The tool is not offered to the model and is refused if called anyway. |
| Write | No write tool may create, change or comment on documents of this DocType. |
| Field | The field is treated like a blocked field: not read, not written, not sent to the provider. For a child table row, name the child DocType. To hide a whole table, name the table field of the parent. |

Deny wins: one role with a rule is enough, and System Manager is not exempt. For the Frappe user `Administrator`, only the roles listed on the user (plus `All` and `Desk User`) count. A rule applies from the next lookup on.

With a field rule, some things stop working on purpose:

- Query and Script reports on a DocType with a restricted field (in the DocType or one of its child tables) do not run. They can compute or rename any column. Report Builder reports run without the field.
- Keyword search on a DocType whose global search includes a restricted field only searches the visible fields of the main document, not its child rows.
- A sum, average, minimum or maximum of an amount is refused if its currency field is restricted.

What a field rule does not cover:

- The same value stored elsewhere: a field filled by "fetch from", a copy in another DocType, the document name if it is built from the field, comments, attachments, emails and free text.
- A Query or Script report of another DocType that joins the field under a different column name.
- Answers already given. Earlier messages of a conversation are sent again with the next question.
- The search index. It holds field level 0 text for all users and is filtered when a question is asked, so the embedding provider still receives the field.
- Tools of other apps that read without `compass_ai.field_access`.

## Redaction

Before text goes to a provider, Compass replaces API keys, tokens, private keys, passwords and Swiss AHV numbers that it recognises with a placeholder. This cannot be switched off. Two more kinds have a switch in the general settings, both on by default:

- Payment card numbers
- IBANs

Redaction is pattern matching and misses values. Names, email addresses, phone numbers and postal addresses are not redacted. The full list of what is recognised and what is not is in [Data and privacy](data-and-privacy.md#redaction). To keep a field away from the provider, block it.

## Summary per DocType

The button "Summarise" is available for every regular DocType of an app whose records Kai may read, except the DocTypes you list under Settings, Summaries. See `summary.md`.

## Tools and skills

- The read-only tools of Compass are on by default. They only read records of apps that you switched on for records under Apps and knowledge.
- Tools that change data need one more switch, see the next section.
- Tools and skills that other apps add through hooks are off by default. Switch them on in `Compass Settings`.
- Manual skills are `Compass Skill` documents written in the Desk. They are on by default. A skill is text for the model and cannot grant a tool or a right.

## Write tools with approval

Kai can propose changes. It never writes by itself: a person sees the proposal and approves it, and Compass then writes with that person's rights.

This is off after install. Switch on `Allow write actions` under Settings, General and save. The change is recorded in the audit log. The three tools are then on, and you can switch each one off under Tools and skills:

| Tool | Proposes |
|---|---|
| `add_comment` | A comment on one document, up to 4,000 characters |
| `update_document` | New values for up to 20 named fields of one document |
| `create_draft` | A new draft with up to 20 field values |

How a proposal works:

- It appears as a card in the chat with the document, each field with its old and new value, or the text of the comment. The user approves, edits or rejects it. An edit can change values, not the document, and cannot add fields.
- All open proposals of a user, including those of agents, are on the page `/compass/approvals`.
- Only the user for whom the proposal was made can decide it. An administrator cannot approve for someone else.
- On approval Compass checks again: the switches, restrictions, policies of other apps, the rights of the user including field levels, and blocked fields. If the document changed since the proposal, nothing is written and the user has to ask again.
- A proposal is executed at most once and expires after 7 days.
- If you switch write tools off, open proposals can no longer be executed.

What is not possible:

- Submit, cancel, delete, rename or send email.
- Changing a submitted or cancelled document. Comments on it are possible.
- Changing rows of a child table in an existing document. A new draft can have up to 20 rows per table.
- Attachments, read-only fields, password fields and the workflow state.
- Users, roles, scripts, email, workflow and other configuration (modules Core, Custom, Email, Integrations, Automation and Workflow), single DocTypes and Compass own records. A DocType made on your site is not refused for its module.
- Values that contain a redaction placeholder. The user makes such a change in the form.
- Write tools from other apps. Compass lists them as not supported.

An approved change runs the normal logic of the DocType, like saving the form. That can have further effects, for example notifications set up on your site. Kai is not told whether a proposal was approved or rejected. On a failed proposal in the chat, "Fix with Kai" sends the error and the proposed values as a message, marked as data, so that Kai can propose a corrected one.

## Agents

An agent is a set of instructions that runs hourly, daily or weekly as the user who created it. [Scheduled agents](agents.md) describes how to create one.

- Creating and running agents needs the roles `Compass User` and `Compass Agent Builder`. There is no separate switch for agents: assigning the second role allows them. Compass installs no agent, and a new agent is off.
- An agent uses only the tools its owner selected, within the switches and restrictions that apply to the owner. Write tools only create proposals, which the owner has to approve.
- A run has the limits of a chat answer: 6 model steps, 12 tool calls and 10 minutes. Each run costs tokens at your provider without anyone watching. The daily token limit of the owner stops it.
- An agent has one run at a time. While proposals of a run are open, the next run does not start.
- Agents need the Frappe scheduler and a worker for the queue `long`. They start no runs while Compass is switched off.
- Only the owner sees an agent, its runs and its proposals. As an administrator you see the events in the audit log, not the instructions or results. To stop the agents of a user, remove the role `Compass Agent Builder` or disable the user. Compass switches the agent off when it is next due.

## Limits and retention

- Daily token limit per user: 200,000 by default. 0 means no limit, negative values are refused. Without a limit, nothing in Compass caps the daily cost at your provider. Agent runs count on the limit of their owner.
- Retention of conversations: 90 days by default, at least 1. A daily job deletes older conversations with their proposals, and finished agent runs of the same age. The job does nothing while Compass is switched off.

## Audit log

Compass records administrative changes as `Compass Audit Event`: who changed what, and when. This covers settings, providers, private address approvals, blocked fields, the per-app switches, tools and skills, summary DocTypes and retention. It also covers restrictions, each step of a proposal (proposed, approved, rejected, executed, failed, expired) and agents (created, changed, deleted, stopped, run started, run finished). Reading is not recorded: questions, answers and read-only tool calls are not in the log.

- The page `/compass/settings/audit` lists the events and filters them by action, user, record or type, and date. It needs the role `Compass Admin`. `System Manager` can read the DocType in the Desk.
- Events cannot be created, changed or deleted by hand.
- Events hold names and field names, never record contents, field values of records or keys. Settings values such as the retention days or a switch are included.
- Retention is 365 days by default (`Audit log retention days`, at least 1). A daily job deletes older events, also while Compass is switched off. Lowering the value is itself recorded.
- An event is written after the action is committed. If writing it fails, the action stays and the failure is logged, so the log is not a guarantee against an operator or a database fault. Anyone with database or `bench` access can change it.
- To forward events elsewhere, register your own sink in `compass_audit_sinks` (see `../architecture/extension-hooks.md`).

## Without a provider or without VECTOR

- No enabled provider or `Enabled` off: AI is off. Users see "AI is off". Nothing is sent anywhere.
- No `VECTOR` support: search is off and the settings say so. Chat and tools work.

## Switch off

Clear `Enabled` in `Compass Settings`. Stored conversations, agent runs and the index stay. The daily deletion of old conversations also stops until you switch Compass on again. See `operations.md` for uninstall.
