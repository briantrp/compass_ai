# Operations

## Operations view

The page `/compass/settings/ops` shows, for today, the last 7 days or the last 30 days: token usage and errors per day, the errors of each provider and tool (today and in the period), and the open and failed documents of the search index. It needs the role `Compass Admin`. The admin method `ops_overview` returns the same counters for up to 90 days, including the cost.

The column `Last test` shows `Works`, `Failed` or `Not tested`. A provider counts as not tested until you test it again after a change to its connection. A deleted provider stays in the list without a test result while it has usage in the period. Tools appear only if they had an error in the period.

If the search index needs a rebuild, the page `/compass/settings/apps` says so and asks you to confirm it. The state of search (`rag_state`) is stored in `Compass Settings`: `off`, `unavailable`, `needs_reindex`, `reindexing` or `ready`.

## Logs

Compass writes to `frappe.logger("compass_ai")`. Logs hold counters, names and error classes. They do not hold questions, answers or document text.

## Update order

Update `compass_ai` first, run `bench --site <site> migrate`, then update the apps that use its hooks. Changes to the hook contract are listed in `CHANGELOG.md`.

## Rollback

Clear `Enabled` in `Compass Settings`. Data stays.

## Restore

After restoring a backup, check the index state in `Compass Settings`. If unsure, confirm a rebuild of the index.

## Uninstall

```
bench --site <site> remove-from-installed-apps compass_ai
```

The table `compass_chunk` is kept. Remove it by hand when you no longer need it:

```
DROP TABLE compass_chunk;
```
