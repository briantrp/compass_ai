# Chat

Kai answers questions about your documents, with your permissions. There is no release yet. The cards for proposed changes and the page `Pending approvals` have not been checked in a browser yet.

## Open the chat

- The page `/compass/chat`.
- The round button at the bottom right of the Desk. It opens a panel over the current page.
- The shortcut Ctrl+Shift+K or Cmd+Shift+K in the Desk. It opens and closes the panel.
- `Compass`, then `Ask Compass`, on a saved document.

You need the role `Compass User`, and an administrator must have switched AI on. Otherwise the Desk shows no button.

## Context

In the Desk panel, the document you are looking at goes along with each question. It is shown above the input and changes when you open another document. Remove it there if a question should go without it. Compass reads the document with your permissions each time. If you may not read it, or its app is not switched on for records, the question is sent without it and the panel says so.

The page `/compass/chat` does not add a document by itself.

## During an answer

- Stop ends the answer. Text received so far stays.
- You can type the next question while Kai answers. It waits in a queue and is sent afterwards.
- Sources link to the documents the answer used. You only see sources you may read.
- Tool chips show which tool ran, not the data it returned.

## Proposed changes

If an administrator switched on write actions, Kai can propose a comment, new field values or a new draft. The proposal appears as a card. Nothing is written until you approve it, and you can edit or reject it. Open proposals are also listed under `Pending approvals` (`/compass/approvals`). They expire after 7 days.

## Delete a conversation

You can delete your own conversations. Only you see them. Administrators do not.

## When it does not work

- "AI is off": AI is switched off or no tested provider is set. Ask an administrator.
- "Your daily AI limit is reached": your daily token limit is used up. It resets at midnight. Without a limit set by the administrator, this does not appear.
- Provider error: the model did not answer. Try again later.
