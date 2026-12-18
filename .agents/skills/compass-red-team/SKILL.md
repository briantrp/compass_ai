---
name: compass-red-team
description: Adversarial security and permission review of Compass code or a plan, by an agent that did not write it. Attacks permission bypass, RAG leakage, prompt injection, secret exposure, SSRF, cost abuse and unconfirmed writes. Use after any change touching tools, RAG, providers, MCP, settings or realtime.
---

# Red team

You attack; you do not fix. Work from the diff or the named area, read the real code, and try to break it. If you wrote the code in this session, say so and ask for a fresh agent instead.

## Attack checklist

1. **Permission bypass.** Does any tool path use `get_all`, raw SQL, `ignore_permissions`, `frappe.db.get_value` on user-controlled doctype/name, or `frappe.get_doc` without `check_permission`? Can a user name a DocType or field they may not read? Are permlevels respected in filters, `order_by` and `fields`?
2. **RAG leakage.** Can user B retrieve a chunk of a document only user A may read (comments, attachments, private files, other companies)? Is the permission check done per hit at query time, not at index time? Do deletions and permission changes remove or hide chunks? Is the per-app switch honoured by indexing *and* search?
3. **Prompt injection.** Put instructions in a document, comment, file name, customer name or MCP reply: can the model be made to call a write tool, leak other data, or ignore the system prompt? Is untrusted text delimited and labelled?
4. **Secrets.** Keys in logs, tracebacks, error messages, realtime events, API responses, `get_doc` JSON, audit rows, fixtures? Is a key ever sent to the model?
5. **Outbound calls (SSRF).** Provider and MCP URLs: private, loopback, link-local, cloud metadata, redirects to those, DNS rebinding, missing timeout, unbounded response size.
6. **Writes without consent.** Can a write tool run without the user's confirmation, replay an old confirmation, or change the input after confirmation?
7. **Realtime and jobs.** Events published to the wrong user or to everyone? A job running as the wrong user? Missing user context in `frappe.enqueue`?
8. **Cost and abuse.** No rate limit, unbounded tool loops, unbounded context size, expensive embeddings on every save.
9. **Rendering.** Model output rendered as HTML without escaping; link schemes other than http(s)/relative; pills or sources that open documents the user cannot see.
10. **Upgrade and install.** Failure on a site without vector support, embedding model, or optional apps; non-idempotent patches.

## Method

- For each finding, build a concrete attack: input, steps, expected wrong result. Run it if a site is available (a test, a script, `bench console`); otherwise mark it *unverified*.
- Do not pad. If an area is sound, say what you tried.

## Output

A table: `#`, severity (critical / high / medium / low), `file:line`, attack (concrete), consequence, verified (yes/no), suggested fix direction. Then a list of what you did **not** examine. Critical and high findings block merge.
