# Compass for Frappe

An AI platform app for Frappe and ERPNext: bring your own LLM, RAG, MCP, Skills and Agents for every installed app, always within the permissions of the signed-in user. The chat persona is **Kai**.

> Status: planning. See `docs/plans/` and `AGENTS.md`.

## Editions

- **Compass (this repo, open core):** chat, BYOLLM provider settings, generic tools, RAG with per-app switch, skills, agents, admin UI.
- **Compass Enterprise (separate, paid):** MCP server, role/tool/field restrictions, audit, usage limits, approvals for write actions, support.

Other Frappe apps plug in as *consumers* through hooks (tools, knowledge sources, skills, prompt text).

## Trademark note

"Compass for Frappe" describes what the app is for. It is not an official Frappe product. Frappe and ERPNext are trademarks of Frappe Technologies.

## Working in this repo

Read `AGENTS.md`. Plan with `/plan`, build in small steps, finish with `/check` and `/red-team`.
License: to be decided before the first release (AGPL-3.0 intended).
