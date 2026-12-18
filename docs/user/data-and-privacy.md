# Data and privacy

## What goes to which provider

| Data | Goes to |
|---|---|
| Your question and the conversation so far | Chat provider |
| Text excerpts from documents you may read | Chat provider |
| Results of tools that ran for you | Chat provider |
| The one document you summarise | Chat provider |
| Texts of indexed documents | Embedding provider |

Nothing goes to Infometis or Anthropic. The providers are the ones the administrator configured, which can be a model you host yourself.

## What never goes

- Password fields.
- Fields an administrator blocked.
- Fields you have no permission to read, including fields above your permission level.
- Documents you may not read.

## Who sees a conversation

Only its owner. `Compass Admin` and `System Manager` do not. The Frappe user `Administrator` passes every permission check in Frappe, so it can read the tables directly like any record.

## Permissions

Every question is checked again with your current rights. If a right is withdrawn, the next answer no longer uses the data.

## Retention and deletion

Conversations older than the retention period (90 days by default, set by the administrator) are deleted by a daily job. Deletion is hard. Copies in database backups stay until the backup rotates. Deleting a user deletes the conversations of that user.
