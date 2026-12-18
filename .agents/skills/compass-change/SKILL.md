---
name: compass-change
description: Apply a change request to an existing Compass plan or feature. Pulls the change through PRD, design, test list and plan with a new version line and change log, and reopens the approvals it affects. Use when scope, behaviour or design of planned or built work changes.
---

# Change

Goal: documents and code never drift apart.

## Steps

1. **Find the plan** in `docs/plans/<slug>/`. If there is none and the change is larger than a text or label edit, run `compass-plan` instead.
2. **State the change** in one or two sentences and list what it affects: PRD, design (incl. Integration), tests, plan, code, permissions, patches, translations.
3. **Update every affected document.** Add a version line at the top (`v3 | 2026-..-.. | reason`) and an entry in `changelog.md` (what changed, why, who asked).
4. **Reopen approvals** the change touches: in `status.md` mark them `reopened` with date and reason. Never write a new approval for the user.
5. **Check consequences** in the Integration section: permissions, data leaving the instance, migrations for sites already installed.
6. **Stop and ask** for approval of the affected documents before changing code, unless the change is only a text or label.
7. After approval: change code in small steps, tests first for new behaviour, then run `compass-check`.

## Rules

- Do not silently widen scope. A new need is a new change entry.
- A change that weakens a security rule in `AGENTS.md` is refused and reported to the user, not applied.
