# Data and privacy

## What goes to which provider

| Data | Goes to |
|---|---|
| Your question and the conversation so far | Chat provider |
| Text excerpts from documents you may read | Chat provider |
| Results of tools that ran for you | Chat provider |
| Instructions of your agents and the results of their tools, on the schedule you set | Chat provider |
| The one document you summarise | Chat provider |
| Texts of indexed documents | Embedding provider |

Nothing goes to Infometis or Anthropic. The providers are the ones the administrator configured, which can be a model you host yourself.

## What never goes

- Password fields.
- Fields an administrator blocked.
- Fields an administrator restricted for one of your roles (limits: see the administrator guide, "Restrictions per role").
- Fields you have no permission to read, including fields above your permission level.
- Documents you may not read.

## Redaction

Before text is sent to a provider, Compass replaces some values with a placeholder such as `[redacted: IBAN]`. The value is not logged.

| Kind | Switch |
|---|---|
| API keys and tokens of common vendors (also webhook URLs and bot tokens of some), bearer tokens, JSON web tokens, the Frappe session cookie (`sid=`) | always on |
| Private key blocks | always on |
| Passwords and secrets written as `password: value` or `token=value`, and passwords in URLs | always on |
| Passwords in a sentence or table cell in English, German, French or Italian (`das Passwort ist ...`), if the value looks like a password: it has a digit, a symbol or a capital inside the word, or is in quotes | always on |
| Swiss AHV numbers (756 prefix, valid check digit) | always on |
| Payment card numbers (known issuer prefix, valid Luhn check digit) | Compass Settings, on by default |
| IBANs (country length, valid mod 97 check) | Compass Settings, on by default |

It applies to your question, the history, the open document, search excerpts, tool results, prompt additions of other apps, summaries, next steps, embedding input and index text. Your question is stored already redacted, and so are the answers of the model. While an answer streams, Compass holds back its last words until they are known to be harmless.

You see the placeholder in your own question and in answers. The chat shows a short note while it answers if something was redacted, and summaries and next steps end with one. Your documents are not changed.

### Limits

Redaction is pattern matching. It lowers the risk, it does not remove it. Do not rely on it to make confidential data safe to send.

- **Names, email addresses, phone numbers, postal addresses, salaries and all other personal data are not redacted.** They are sent as they are.
- In a sentence, a password made of plain words ("the password is summerholiday") is not recognised. Nor is one behind a word other than those for password ("pass", "login", "PIN", "access code"), after more than a few words, or in another language. Of several values after the word, the later ones are replaced only if a slash with a space separates them ("Password: admin / secret1"), not after a comma or "and".
- In a table, the cell directly after the word and the column below a heading such as "Password" or "WLAN-Passwort" are checked. This works for tables with `|` and for text separated by tabs, semicolons or commas. A plain word in such a column is kept, and so are a value with fewer than four characters and most of a value with spaces in it.
- A password column is not recognised if its heading says more than that ("Password in use"), if the columns are lined up with spaces only, or if a cell contains a line break. Columns with other secrets, for example "API key", are not checked.
- After `password:` or `api_key:`, values shorter than four characters are kept. After `token:` or `secret:`, a value needs at least eight characters and a digit.
- A key of an unknown format without a keyword in front of it is not recognised.
- A value that is split by line breaks, spelled out, encoded, translated or placed in an image or a binary file is not recognised. Neither are numbers grouped in unusual ways.
- A harmless value can be replaced by mistake, for example an ordinary word after `Password:`, a ticket number after "password reset ticket:", or a long number that happens to pass the card check.
- Messages stored and index entries written before this feature, or before a switch was turned on, stay as they are in the database. They are redacted when they are sent. Rebuild the index to replace old index entries.
- Titles of source documents shown under an answer, and the documents, comments and attachments themselves, are not changed.
- If a request fails with an error, the Frappe error log or web server logs of your site may contain the request as you sent it.

## Who sees a conversation

Only its owner. `Compass Admin` and `System Manager` do not. The Frappe user `Administrator` passes every permission check in Frappe, so it can read the tables directly like any record.

## Permissions

Every question is checked again with your current rights. If a right is withdrawn, the next answer no longer uses the data.

## Proposals and agents

When Kai or an agent proposes a change, Compass stores the proposal in your site: the document, the old and new field values or the text of the comment, and your decision. Only you see it. If you lose access to the document or a field, the proposal no longer shows you its values.

Compass also stores the instructions of an agent, and for each run the result text, the steps with a short summary of the tool arguments, and the sources. Only the owner of the agent sees them. The instructions are stored redacted.

The Frappe user `Administrator` can read these records too.

## Audit log

Compass stores who made an administrative change, who proposed or decided a change to a document, and what happened to agents and their runs: the user id (usually the email address), the time, the kind of event and the names of the records and fields concerned. It holds no record contents. Only `Compass Admin` and `System Manager` read it. It is deleted after 365 days by default. Deleting a user does not delete that user's audit events.

## Retention and deletion

Conversations older than the retention period (90 days by default, set by the administrator) are deleted by a daily job, together with their proposals. Finished agent runs and decided proposals of agents are deleted after the same time. The job runs only while Compass is switched on. Agents stay until their owner deletes them, which also deletes their runs.

Deletion is hard. Copies in database backups stay until the backup rotates. Deleting a user deletes the conversations, proposals, agents and runs of that user. A change that was approved stays in the document.
