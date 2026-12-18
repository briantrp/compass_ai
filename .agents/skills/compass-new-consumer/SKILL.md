---
name: compass-new-consumer
description: Scaffold or review the integration of another Frappe app as a Compass consumer (tools, knowledge sources, skills, prompt contributions). Use when connecting an app such as lizenzverwaltung to Compass.
---

# New consumer

A consumer is an app that plugs into Compass **through hooks only**. Compass never imports it. The hook names below are the *planned* contract; confirm them against `docs/architecture/extension-hooks.md` once that file exists, and use `compass-change` if the contract must grow.

## Steps

1. **Read** the consumer app's DocTypes and permissions. List what an assistant should do with them: questions, lookups, actions.
2. **Decide per capability** with the user: read-only tool, write tool (needs confirmation), knowledge source (RAG), skill, prompt text.
3. **Write a short plan** with `compass-plan`; the Integration section lists the consumer's DocTypes and which are allowed into RAG.
4. **Add to the consumer's `hooks.py`** (planned names):
   - `compass_tools = ["<app>.compass.tools.<ToolClass>"]` one class per tool, one file per tool
   - `compass_knowledge_sources = [{"doctype": "...", "fields": [...], "attachments": True}]`
   - `compass_skills = ["<app>/compass/skills/<name>.md"]`
   - `compass_prompt_contributions = ["<app>.compass.prompt.contribute"]`
5. **Each tool**: name, description, JSON-schema input, `execute()` using `frappe.get_list` / `check_permission` as the current user, returns plain JSON without secrets. Tool descriptions say when *not* to use the tool.
6. **Tests**: a two-user permission test per tool; a test that a field above permlevel is not returned.
7. **Admin**: the app appears in the Compass "Apps and knowledge" page with the RAG switch off until an admin turns it on.
8. Run `compass-check` and `compass-red-team` on the consumer's tools.

## Rules

- No access to another app's data beyond what its DocType permissions give the user.
- No keys, no license secrets, no password fields in tool output.
- Do not put business rules in prompt text that belong in the tool.
