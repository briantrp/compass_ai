# Summary of a document

Compass can summarise one document for you at the press of a button. The result appears in a dialog a few seconds later.

## Who sees the button

The button appears on a document only if an administrator enabled summaries for its document type, AI is on, and you have the role Compass User and read access to that document.

## What goes to the AI provider

Only the readable, unblocked fields of the one document you are looking at, up to 24,000 characters. Fields you may not read and fields an administrator blocked are left out. The provider is the chat provider from the Compass settings.

Nothing is stored. The summary exists only in your dialog, and it is sent only to you. If your access to the document is withdrawn while the summary is being written, you get an error instead of the text.

## Limits

- 10 requests per minute and user.
- The summary counts on your daily token limit.
- The summary has at most about 200 words.

## Messages

- `too long`: the document has more than 24,000 characters of readable text. It is not summarised.
- `empty`: there is no readable text in the document.
- `AI off`: AI is switched off or no tested chat provider is set.
- `limit reached`: your daily limit is used up. It resets at midnight.
- `provider error`: the provider did not answer. Try again later.
