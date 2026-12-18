# Third-party notices

Compass for Frappe copies and adapts source code from the projects below. The packages it only depends on
(Vue, Tailwind CSS, reka-ui, lucide-vue-next, embla-carousel-vue, VueUse, marked, DOMPurify and others) keep
their own licences in `node_modules`.

## shadcn-vue (MIT)

- Source: https://github.com/unovue/shadcn-vue, copied with the official CLI (`shadcn-vue@2.9.0`, style `reka-nova`).
- Copyright (c) 2023 unovue. Licence: MIT.
- Where: `frontend/src/chat/ui/`.
- Changes by Compass: imports point to `@/lib/utils` and `lucide-vue-next`; the overlay parts (dialog, alert dialog,
  sheet, dropdown menu, tooltip, hover card) portal into the shadow root of the desk bubble (`@/lib/portal`);
  the sidebar provider stores no cookie; a few visible texts go through `__()`.

## AI Elements Vue (Apache License 2.0)

- Source: https://github.com/vuepont/ai-elements-vue, commit `ef595379fb6678c36dec9a453e8e3302a295a52b`.
- Copyright 2025 cwandev. Licence: Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0),
  checked against the `LICENSE` file of the repository.
- Where: `frontend/src/components/ai-elements/`. Every changed file carries a header comment that names the source.
- Components used: chain-of-thought, checkpoint, confirmation, context, conversation, inline-citation, loader,
  message, model-selector, plan, prompt-input, queue, reasoning, shimmer, sources, suggestion, task, tool.
  Status per component: `.agents/features/phase-1-foundation/impl/AI-ELEMENTS.md`.
- Changes by Compass, in general: imports point to the shadcn-vue copy in `frontend/src/chat/ui/` and to
  `lucide-vue-next`; texts go through `__()`; the AI SDK types (`ai` package) are replaced by `types.ts`;
  the price calculation of `context` (`tokenlens`) is removed; no `motion-v` (the shimmer is plain CSS);
  no `vue-stream-markdown`, `vue-stick-to-bottom` or code highlighting.
- Changes by Compass, per component: shimmer (CSS keyframes instead of motion-v), loader (decorative only),
  reasoning (opens while the model thinks, closes when the answer starts, plain text), tool (three states, no duration),
  sources (fixed label with a count), conversation (own stick-to-bottom logic), prompt-input (v-model, no attachments),
  message and suggestion (layout of the Compass chat).

## tw-animate-css (MIT)

- Source: https://github.com/Wombosvideo/tw-animate-css. Copyright (c) 2025 Wombosvideo. Licence: MIT.
- Used as a build dependency for the animation utilities of the shadcn-vue components.

## reka-ui (MIT)

- Source: https://github.com/unovue/reka-ui. Copyright (c) 2023 UnoVue. Licence: MIT.
- Headless parts under the shadcn-vue components. Dependency, not copied.

## Fonts

- Figtree and Onest, self-hosted through `@fontsource-variable/*`. Licence: SIL Open Font License 1.1.
