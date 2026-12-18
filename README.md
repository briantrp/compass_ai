<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/hero-light.png" />
    <img src="docs/assets/hero-light.png" alt="Compass for Frappe: an AI assistant for Frappe and ERPNext that respects your permissions. Bring your own LLM, RAG, ACL-aware, read-only tools, skills. MCP, agents and write actions with approval are planned." width="100%" />
  </picture>
</div>

# Compass for Frappe

![Frappe](https://img.shields.io/badge/Frappe-v16-0089FF) ![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB) ![License](https://img.shields.io/badge/License-AGPL--3.0%20intended-blue) ![Status](https://img.shields.io/badge/Status-Phase%201-2fb3a6)

Compass is an AI assistant app for Frappe and ERPNext. You connect your own language model (any OpenAI-compatible endpoint). The assistant, called Kai, reads data from the installed apps with the rights of the signed-in user and answers in a full-page chat, in a bubble on Desk forms, and in document summaries.

Compass is not an official Frappe product. Frappe and ERPNext are trademarks of Frappe Technologies.

The screenshots in this file show a demo site with invented companies. The interface language in them is German, the app also ships English, French and Italian texts.

## Status

Phase 1 (Foundation) is built and running on a development site. There is no release yet, and the app has not had a security review by a third party. Expect rough edges.

What exists in phase 1:

- Chat page at `/compass/chat` with saved conversations, streamed answers, visible tool steps, source links and tables.
- Chat bubble on Desk forms, with the open document as context.
- Document summary and "Suggest next steps" in the `Compass` menu of a form (summary is switched on per DocType).
- Provider settings, per-app switches for records and knowledge, blocked fields, tool and skill list, operations view, usage limit per user.
- Read-only tools, skills, search over documents (RAG) when the database supports vectors.
- Hooks for other Frappe apps to add tools, knowledge sources, skills and prompt text.

What is deliberately not built in phase 1:

- Tools that change data (create, edit, comment). Every tool in phase 1 is read-only.
- MCP client or server.
- Agents and automation.
- The Enterprise edition (see below).

### Screenshots

| | |
|---|---|
| ![Chat page](docs/assets/screenshots/chat-light.png#gh-light-mode-only)![Chat page](docs/assets/screenshots/chat-dark.png#gh-dark-mode-only) | ![Bubble on a Sales Order form](docs/assets/screenshots/desk-bubble-light.png#gh-light-mode-only)![Bubble on a Sales Order form](docs/assets/screenshots/desk-bubble-dark.png#gh-dark-mode-only) |
| Chat page with a tool step and a table | Bubble on a Sales Order, the open document is attached as context |
| ![Summary dialog](docs/assets/screenshots/summary-light.png#gh-light-mode-only)![Summary dialog](docs/assets/screenshots/summary-dark.png#gh-dark-mode-only) | ![Suggest next steps](docs/assets/screenshots/next-steps-light.png#gh-light-mode-only)![Suggest next steps](docs/assets/screenshots/next-steps-dark.png#gh-dark-mode-only) |
| Summary of the open document | Suggested next steps with links to related documents |
| ![Providers](docs/assets/screenshots/providers-light.png#gh-light-mode-only)![Providers](docs/assets/screenshots/providers-dark.png#gh-dark-mode-only) | ![Apps and knowledge](docs/assets/screenshots/apps-light.png#gh-light-mode-only)![Apps and knowledge](docs/assets/screenshots/apps-dark.png#gh-dark-mode-only) |
| Provider settings | Per-app switches for records and knowledge |

![Tools and skills](docs/assets/screenshots/tools-light.png#gh-light-mode-only)![Tools and skills](docs/assets/screenshots/tools-dark.png#gh-dark-mode-only)

Tools and skills: each tool can be switched off.

## Features

- **Your own model.** Chat and embedding use separate provider slots. Any OpenAI-compatible endpoint works, including self-hosted ones. Private network addresses must be approved by an administrator per provider.
- **Search over documents (RAG) with a permission filter.** Hits are filtered for the asking user. Search is switched on per installed app.
- **Read-only tools.** `search_records`, `get_record`, `count_records`, `aggregate_records` (the database computes sums and averages), `describe_doctype`, `list_doctypes`, `get_linked_documents`, `get_activity`, `read_comments`, `get_my_work`, `list_reports`, `run_report`, `search_knowledge`. Each can be switched off.
- **Skills.** Text instructions for the model, written in the Desk as `Compass Skill` documents. A skill cannot grant a tool or a right.
- **Page context.** The bubble knows which document is open.
- **Summary and next steps.** Per document, streamed, only for DocTypes an administrator allows.
- **Admin UI.** Providers, apps and knowledge, blocked fields, summaries, tools and skills, operations (provider tests, tool errors, index state).
- **Translations.** German, French and Italian PO files next to the English source.
- **Extension hooks.** Other apps register tools, knowledge sources, skills and prompt contributions. See `docs/architecture/extension-hooks.md`.

## Security principles

- Compass never bypasses user permissions. Tools run as the user, RAG hits are filtered for the user. Password fields and blocked fields never go to the provider or the index.
- An administrator switches each installed app on or off for records and for knowledge.
- Data goes only to the provider you configure. The chat shows which one.
- Text from documents and tool results is treated as data, not as instructions.
- Provider and other outbound calls have a timeout, a size cap, and refuse private network addresses unless an administrator approves them (link-local and metadata addresses are never allowed).

Details: `docs/user/data-and-privacy.md`.

## Install

Requirements:

- Frappe v16 (`>=16.67.0,<17.0.0`, set in `pyproject.toml`).
- A language model endpoint with an OpenAI-compatible API.
- For search over documents: MariaDB 11.7 or newer with the `VECTOR` type. Without it, chat and tools work and search is off.
- To build the frontend: Node 24 or newer and Yarn 1.

```
bench get-app <repository url>
bench --site <site> install-app compass_ai
bench build --app compass_ai
bench --site <site> migrate
```

## Configure

1. Open `/compass/settings/providers` and add a chat provider (base URL, model, key). Optionally add an embedding provider. Run the connection test.
2. Assign the roles `Compass User`, `Compass Admin` and `Compass Agent Builder` to people. Installation creates them but assigns none.
3. Under Apps and knowledge, choose per app whether Kai may read its records and whether it is indexed for search.
4. In the general settings switch `Enabled` on, then ask Kai a first question at `/compass/chat`.

The full guide is `docs/user/admin-guide.md`.

## Roadmap

Planned, not built, no dates. Scope is not fixed.

- Tools that change data, with a confirmation step in the chat and the user's own permissions.
- MCP client, to use tools of external servers.
- Agents.
- Compass Enterprise (separate, paid): MCP server, restrictions per role, tool and field, audit log, usage limits, approval of write actions. Basic permission checks stay in this open edition.

## Development

- Backend tests: `bench --site <site> run-tests --app compass_ai`. Lint and format: `ruff check` and `ruff format`.
- Frontend: `cd frontend && yarn install`, then `yarn lint`, `yarn test`, `yarn build`. The build writes to `compass_ai/public/frontend/`, which is not checked in. `yarn dev` starts Vite on port 5173 and proxies to `COMPASS_SITE_URL` (default `http://localhost:8000`).
- Texts go through `_()` and `__()`. `node scripts/extract-vue-strings.mjs --check` rejects calls that are not plain literals.
- Read `AGENTS.md` before contributing. Larger changes start with a plan in `docs/plans/`. Documentation index: `docs/README.md`.

## License

AGPL-3.0 is intended. The decision is not final and the license file will be added before the first release. Until then the app is marked unlicensed.

## Maintainer

Brian Trepto ([@briantrp](https://github.com/briantrp)), initiator and maintainer.

## Third-party code

The UI uses shadcn-vue (MIT) and AI Elements Vue (Apache-2.0). Copyright notices and changes are in `THIRD-PARTY-NOTICES.md`.
