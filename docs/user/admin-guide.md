# Administrator guide

Build state: the settings, providers, operations view and document summary exist in the backend. The settings pages and the chat page in the browser are still being built. Where this guide describes them, it says "planned". Until then, the same settings are available in the Desk as the DocTypes `Compass Settings` and `Compass Provider`.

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

Compass reads the installed apps and lists them in `Compass Settings`. Switch search on per app. Indexing and answers follow the permissions of the asking user. If you change the embedding provider or model, the index needs a rebuild. The operations view shows this and asks you to confirm the rebuild.

## Blocked fields

Password fields are always blocked. In addition, you can block single fields of a DocType. Blocked fields never go to a provider or into the index. Field types outside an allow list are also excluded.

## Summary per DocType

The button "Summarise" appears only for DocTypes listed under summaries in `Compass Settings`. The default is off. See `summary.md`.

## Tools and skills

- Compass own read-only tools are on by default.
- Tools and skills that other apps add through hooks are off by default. Switch them on in `Compass Settings`.
- Manual skills are `Compass Skill` documents written in the Desk. They are on by default. A skill is text for the model and cannot grant a tool or a right.

## Limits and retention

- Daily token limit per user: 200,000 by default. 0 means unlimited.
- Retention of conversations: 90 days by default. A daily job deletes older conversations.

## Without a provider or without VECTOR

- No enabled provider or `Enabled` off: AI is off. Users see "AI is off". Nothing is sent anywhere.
- No `VECTOR` support: search is off and the settings say so. Chat and tools work.

## Switch off

Clear `Enabled` in `Compass Settings`. Stored conversations and the index stay until retention removes them. See `operations.md` for uninstall.
