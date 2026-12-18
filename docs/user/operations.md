# Operations

## Operations view

The admin method `ops_overview` returns usage counters per day and the index state. It is available to `Compass Admin`. The page in the browser is planned. The state of search (`rag_state`) is stored in `Compass Settings`: `off`, `unavailable`, `needs_reindex`, `reindexing` or `ready`.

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
