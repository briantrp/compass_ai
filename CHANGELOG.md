# Changelog

All notable changes are listed here. The extension hooks in `docs/architecture/extension-hooks.md` are fixed for phase 1: changes are additive, and a removed or renamed key is listed as a breaking change.

## Unreleased

Phases 1 and 2 are in development. No release has been made yet. There has been no security review, and the pages for the phase 2 parts (audit log, redaction switches, write tools, restrictions, agents) have not been checked in a browser.

Added:

- Audit log: DocType `Compass Audit Event`, built-in sink, admin page, own retention (365 days by default) and new event names for actions.
- Redaction of keys, tokens, passwords and AHV numbers before text goes to a provider. Payment card numbers and IBANs have a switch, on by default.
- Write tools `add_comment`, `update_document` and `create_draft`. Each call becomes a proposal (`Compass Action`) that the user approves, edits or rejects. Off by default (`Allow write actions`).
- Hook `compass_action_decided`, called with the proposal after each decision.
- Restrictions per role for tools, writing and fields (`Compass Restriction`).
- Scheduled agents (`Compass Agent`, `Compass Agent Run`) that run as their owner.
- Realtime event `compass_ai:agent_run`, sent to the owner of a run when it is queued and each time its status changes.
- Roles `Compass User`, `Compass Admin` and `Compass Agent Builder`.
- Settings, providers, field block list, per-app search switch, usage counters and the operations view.
- All six extension hooks: `compass_tools`, `compass_tool_policies`, `compass_knowledge_sources`, `compass_skills`, `compass_prompt_contributions` and `compass_audit_sinks`.
- Document summary on the Desk.
- Child table rows and Dynamic Link fields in new drafts, a check before proposing that the draft would save, and "Fix with Kai" on failed proposals.
- Charts in chat answers and agent results (frappe-charts). Kai adds one to evaluations; the numbers are copied from tool results by the model.
- Look aligned with Frappe UI: neutral colours, Inter, smaller radii, new chat input.
