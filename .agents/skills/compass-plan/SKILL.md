---
name: compass-plan
description: Plan a new feature or larger change for Compass for Frappe. Asks at most four questions, then writes PRD, design, test list and plan in docs/plans/<slug>/, with an Integration section for Frappe apps, DocTypes, hooks and permissions. Use before building anything larger than a text or label change.
---

# Plan

Goal: a short, reviewable plan the user approves before code is written.

## Steps

1. **Read first.** `AGENTS.md`, `docs/plans/` (existing plans), and the code the feature touches. Do not ask what the repo answers.
2. **Ask at most four questions**, only what changes the design: who uses it (role), what data it touches, what the user must never see, what is explicitly out of scope. Offer 2-3 options with a short reason when a decision is open. Wait for answers.
3. **Create `docs/plans/<slug>/`** from `docs/plans/_template/` (slug: lowercase, hyphens).
4. **Write four documents, short:**
   - `prd.md`: problem, users, goals, non-goals, acceptance criteria as testable sentences.
   - `design.md`: flow, DocTypes and fields, endpoints, UI sketch in words, error states. Must contain the **Integration** section (below).
   - `tests.md`: test list. One line per test: layer (logic / permission / integration / UI), given-when-then. Every tool and every data path has a permission test (user A vs user B).
   - `plan.md`: ordered steps, each small enough for one change set, each ending in something that runs. Mark steps that can run in parallel and steps that touch the same files.
5. **Write `status.md`** with the open approvals. Do not write approvals yourself.
6. **Stop and ask for approval** after PRD+design, and again after tests+plan. An approval is a dated line in `status.md` with the user's own words.

## Integration section (required in design.md)

- Frappe apps involved (core, consumers, ERPNext) and the Frappe version range.
- DocTypes created or changed, with permissions (roles, permlevels).
- Hooks used or added (`hooks.py` keys, new extension hooks other apps may use).
- How user permissions are enforced on every data path (`get_list`, `has_permission`, RAG filter).
- Whitelisted methods with their permission check and HTTP method.
- Realtime events and background jobs.
- Patches and fixtures needed for install and upgrade; behaviour on a site without optional parts (no vectors, no embedding model).
- Extension seam: what is in Compass, what a consumer app adds, which hook connects them.
- Data leaving the instance and where it goes.

## Output rules

- Plain, concrete, no filler. A plan that needs more than ~2 pages per document is too big: split it.
- Name what is *not* done. Mark unverified assumptions as such.
