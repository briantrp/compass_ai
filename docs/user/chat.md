# Chat

Build state: the chat backend (conversations, messages, tools, search) is built. The chat page in the browser is planned and not yet available. This page describes the intended behaviour of phase 1 and will be checked against the page when it exists.

## Open the chat

- The page `/compass/chat`.
- A button on the Desk (planned).
- The shortcut Ctrl+Shift+K or Cmd+Shift+K (planned).

You need the role `Compass User`, and an administrator must have switched AI on.

## Context

When you open the chat from a document, that document is the context. Compass reads it with your permissions. If you lose access during the conversation, the next answer cannot use it.

## During an answer

- Stop ends the answer. Text received so far stays.
- Sources link to the documents the answer used. You only see sources you may read.
- Tool chips show which tool ran.

## Delete a conversation

You can delete your own conversations. Only you see them. Administrators do not.

## When it does not work

- "AI is off": AI is switched off or no tested provider is set. Ask an administrator.
- Limit reached: your daily token limit is used up. It resets at midnight.
- Provider error: the model did not answer. Try again later.
