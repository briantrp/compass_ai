---
name: compass-check
description: Run the quality gate for Compass for Frappe: ruff lint and format, tests, rule checks against AGENTS.md, hook and patch checks. Use before every commit and before asking for review.
---

# Check

Run in this order, stop at the first group of failures and report each as `file:line: reason`.

1. **Format and lint:** `ruff format --check .` and `ruff check .`
2. **Rule scan** (grep-level, against AGENTS.md). Report every hit:
   - `frappe.get_all(` in code reachable from a user or model call
   - SQL built with f-strings, `%` or `+` (`frappe.db.sql(f"`, `.format(`)
   - `ignore_permissions=True`
   - `frappe.db.commit()` outside `patches/` and background jobs
   - `@frappe.whitelist(` without a permission check in the body, or with `allow_guest=True`
   - `eval(`, `exec(`, `new Function`, `innerHTML` with non-escaped data
   - `except:` or `except Exception: pass`
   - strings that look like keys or tokens
   - visible text outside `_()` / `__()`
   - files over 300 lines, functions over 50 lines
3. **Hooks and patches:** every patch in `patches/` is listed in `patches.txt`, is idempotent, and has a test or a stated reason; `hooks.py` loads (import it); `required_apps` and the version range are set; fixtures are filtered.
4. **Tests:** `bench --site <site> run-tests --app compass_ai`. If no site is available, run the pure-logic tests and say clearly that site tests did not run.
5. **Permission tests exist** for every new tool and data path. List any that are missing.
6. **Docs:** plan documents in `docs/plans/<slug>/` match what was built.

## Report

Pass / fail per group, the list of findings, and what could not be run and why. Do not report "all clean" if a group was skipped.
