# Summary of a document

Compass can summarise one document for you at the press of a button. On a saved document in the Desk, choose `Compass`, then `Summarise`. The text appears in a dialog while it is written. From there, or from the same menu, you can also ask for suggested next steps.

## Who sees the button

The button appears if AI is on and you have the role `Compass User`. It is on for every document type of an app whose records an administrator has switched on, except single DocTypes, document types an administrator blocked for summaries and the records of Compass itself.

The server checks the same rules again on every request, and refuses a summary if you may not read the document. Frappe caches the data the Desk loads per user, so after an administrator changes a switch the button can show the old state until that cache is cleared.

## What goes to the AI provider

Only the readable, unblocked fields of the one document you are looking at, up to 24,000 characters. Fields you may not read and fields an administrator blocked are left out. Recognised keys, passwords and similar values are redacted first, see [Data and privacy](data-and-privacy.md#redaction). The provider is the chat provider from the Compass settings.

For next steps, Kai can also look up related records with the read-only tools, with your permissions. Those results go to the provider too. Nothing in your documents is changed.

Compass does not store the text. The summary exists only in your dialog, and it is sent only to you. If your access to the document is withdrawn while the summary is being written, you get an error instead of the text.

## Limits

- 10 summaries and 10 requests for next steps per minute and user.
- Both count on your daily token limit, if one is set.
- The model is asked for 2 to 4 sentences and at most 80 words, or for 3 to 5 next steps. It can deviate.

## Messages

- "The document is too long to summarise.": it has more than 24,000 characters of readable text.
- "The document has no text to summarise.": there is no readable text in the document.
- "Summaries are not enabled for this document type.": the type is blocked, or records of its app are not switched on. Ask an administrator.
- "This document may not be read.": you have no read access to it.
- "AI is switched off.": AI is switched off or no tested chat provider is set.
- "The daily token limit is reached.": your limit is used up. It resets at midnight.
- "The AI provider did not answer.": try again later.
