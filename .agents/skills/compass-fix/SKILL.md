---
name: compass-fix
description: Fix a defect in Compass for Frappe. Reproduce it, name the cause as file:line, search for the same mistake elsewhere, write a regression test that fails before the fix, then fix one place at a time. Use for bugs, not for new behaviour.
---

# Fix

## Steps

1. **Reproduce.** Write down the exact steps and the observed vs. expected result. If it cannot be reproduced, say so and stop; do not guess a fix.
2. **Find the cause.** Name it as `path/file.py:line` with one sentence on *why* it fails. Check logs (`logs/worker.error.log`, `logs/web.error.log`) before theorising. Stale processes and wrong `sys.path` are a known cause of "module not found" in jobs.
3. **Search for the same mistake.** `rg` for the pattern across the repo and list every hit. Permission and SQL mistakes usually repeat.
4. **Write the regression test first.** It must fail on the current code. Run it and show the failure. A fix without such a test is not done (exception: pure UI text).
5. **Fix one place at a time.** After each place, run the test and the related tests.
6. **Run `compass-check`.** If the defect touched permissions, tools, RAG, providers or secrets, also run `compass-red-team` on the affected area.
7. **Report:** cause (`file:line`), places fixed, test names, what is still unverified.

## Rules

- Smallest fix that removes the cause. No refactoring in the same change.
- If the cause is a design problem, stop and use `compass-change`.
