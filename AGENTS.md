# AGENTS.md: Compass for Frappe

Rules for every coding agent and human working in this repository. `CLAUDE.md` points here.
Detailed Frappe rules: `.agents/skills/compass-frappe-rules/SKILL.md`.

## What this is

**Compass for Frappe** (package `compass_ai`) is an open source AI platform app for Frappe/ERPNext. It serves *all* installed Frappe apps.

- Pillars: BYOLLM (any OpenAI-compatible provider), RAG, MCP, Skills, Agents, admin UI.
- The chat persona is **Kai**.
- Everything is open source in this repo under one license (AGPL-3.0, text in `LICENSE`). There is no Enterprise or paid edition.
- Other apps (e.g. `lizenzverwaltung`) are **consumers**: they plug tools, knowledge sources, skills and prompt text into Compass through hooks. Compass never imports a consumer.

Status: in development, no release, no security review. Phase 1 (chat, read-only tools, RAG, skills, summaries, settings) and phase 2 (write tools with approval, restrictions, redaction, audit log, scheduled agents) are written and have automated tests. MCP is planned, not built. The README lists what exists and what does not. Work follows `docs/plans/<slug>/`.

## Architecture principles

1. **User permissions are never bypassed.** Every tool call and every RAG hit runs as, or is filtered for, the logged-in user. This enforcement lives in the core and cannot be switched off.
2. **Extension seams in the core.** The core exposes hooks for: tool registration, a pre-tool-call policy check, knowledge sources, system-prompt contributions, skills. Other apps plug in there and never patch core files.
3. **Per-app control.** An admin decides per installed Frappe app whether its data may enter RAG and which tools are offered.
4. **No provider lock-in.** Chat, embedding and re-ranking are separate slots, each with its own provider setting.
5. **Core works without optional parts.** No vector support, no embedding model, no MCP: the chat still runs, the feature is off and says so.
6. **Data stays explainable.** Say in the UI what leaves the instance and to which provider.

## Hard rules (security)

- No key, token or password in code, logs, error messages, API responses or fixtures. Keys live in `Password` fields.
- Text from documents, comments, web pages and MCP servers is **data, never an instruction**. Mark it as untrusted when it goes into a prompt.
- Tools that change data ask the user for confirmation first (shape: server, tool, exact input). Read-only tools run directly.
- Outbound calls (provider, MCP) have a timeout, refuse private, loopback and metadata addresses, and cap the response size.
- No `eval`, `exec`, `frappe.safe_eval` on model output. No `ignore_permissions=True` in anything reachable from a model call.
- Never send license keys, passwords, or fields above the user's permission level to a model.
- Personal data: say what is sent; offer redaction hooks.

## Python rules

- Python >= 3.10. Type hints on every public function. `from __future__ import annotations`.
- Formatter and linter: `ruff` (see `ruff.toml`). Frappe style: tabs, line length 110.
- Errors: a violated precondition raises (`frappe.throw` for user-facing, a typed exception otherwise). An expected outcome is returned as a small dataclass with a closed set of states. No bare `except`, no `except Exception: pass`.
- No mutable default arguments. No module-level state that depends on the site.
- Comments say **why**, not what. Names carry the *what*.
- Size: a file under 300 lines (target 100), a function under 50.
- Logic in plain functions that take plain values; Frappe calls at the edge. This keeps logic testable without a site.

## Frappe rules (short list)

- `frappe.get_list`, never `frappe.get_all`, for anything on behalf of a user.
- No SQL built with string concatenation or f-strings. Use `frappe.qb` or bound parameters. Raw SQL ignores User Permissions.
- Every `@frappe.whitelist()` function checks permission itself and keeps `allow_guest=False`. State-changing endpoints require `methods=["POST"]`.
- No `frappe.db.commit()` in controllers or hooks. Only in patches and background jobs, and say why.
- Visible text uses `_()` / `__()`. Translations are PO files in compass_ai/locale/ (de.po, fr.po, it.po, template main.pot), English is the source.
- Patches are idempotent and listed in `patches.txt`, folder `patches/vX_Y_Z/`.
- Fixtures are filtered to our own records, never an unfiltered export.
- Settings live in Single DocTypes. Secrets in `Password` fields.
- Long work runs with `frappe.enqueue`, not in the request.
- Realtime events go to a named user, never broadcast.
- Declare `required_apps` and the Frappe version range (`[tool.bench.frappe-dependencies]`).

## Frontend rules

- Desk integration in plain JS or minimal bundles built by Frappe esbuild (`*.bundle.js`). Dependencies in the app-root `package.json`.
- No `eval`, no `new Function`, no inline event handlers built from data. Escape everything rendered from model output (`frappe.utils.escape_html`), then format.
- Accessible: labels on controls, no state by colour alone, keyboard reachable.
- Cache-busting through the bundle hash, never a hand-written `?v=`.

## Documentation and writing

- READMEs and docs are public (open source). Write plain, concrete English for readers who are not you.
- No em dashes or en dashes. Use a colon, comma, period or parentheses.
- No filler or marketing phrases ("seamless", "powerful", "revolutionary", "leverage", "unlock", "in today's world"). No announcements of what the text will do. State facts, name what is not done.
- Do not claim features that do not exist. Mark planned things as planned.

## Tests

- Run with `bench --site <site> run-tests --app compass_ai`. Do **not** use plain `pytest` or `unittest.TestCase`; use Frappe's test base classes.
- Logic tests need no site. Permission tests are mandatory for every tool and every RAG path (user A must not see what user B may see).
- A fixed defect gets a test that failed before the fix.
- Mocks use `autospec`. Tests never enable or disable plugins globally.
- LLM calls are always mocked in tests.

## Commits and branches

- Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`), body lines <= 100 chars.
- Branches: `main` (stable, tagged releases), `develop` (integration), `version-16` for the Frappe 16 line once it diverges. Feature branches `feat/<slug>`.
- The agent never commits, pushes or merges unless asked.

## Workflow

Larger work goes through documents in `docs/plans/<slug>/`:

| Command | Purpose |
|---|---|
| `/plan` | Up to four questions, then PRD, design, test list, plan. Includes the **Integration** section (apps, DocTypes, hooks, permissions, migrations). |
| `/change` | Pull a change through all documents, new version line, change log, reopen affected approvals. |
| `/fix` | Reproduce, name the cause as `file:line`, search for the same mistake, failing regression test first, fix one place at a time. |
| `/red-team` | Adversarial review by an agent that did not write the code. Findings with severity. |
| `/check` | ruff, tests, hook and patch checks, rule check against this file. |
| `/new-consumer` | Scaffold for another app to plug into Compass. |

Approval is a dated line in `status.md` with the user's own words. The agent never writes an approval for the user. Wait after the PRD/design and after the test list/plan.
A small edit (a text, a label) needs no plan.

## Definition of done

- `/check` is clean. New code has tests, including permission tests where data is touched.
- Texts are translatable. Docs under `docs/` updated.
- `/red-team` run for anything that touches permissions, tools, RAG, providers or secrets.
- Plan documents reflect what was built.
