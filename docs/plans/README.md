# Plans

One folder per feature: `docs/plans/<slug>/`, created by `/plan` from `_template/`.

| File | Content |
|---|---|
| `prd.md` | Problem, users, goals, non-goals, acceptance criteria |
| `design.md` | Flow, DocTypes, endpoints, UI, **Integration** section |
| `tests.md` | Test list incl. permission tests |
| `plan.md` | Ordered, small steps |
| `status.md` | Approvals (dated, with the user's own words), state |
| `changelog.md` | Created by `/change` |

Approvals are written by the user's words, never by the agent.

Plan folders (`docs/plans/<slug>/`) are git-ignored on purpose: they are local working documents. Only this readme and `_template/` are tracked.
