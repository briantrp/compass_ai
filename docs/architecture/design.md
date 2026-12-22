# Design tokens

Status: decided 2026-12-18. Source for every color, font and shape used by the chat, the admin pages and later a portal. Code reads these as CSS variables, never as literal values.

## Origin of the colors

The colors follow the public product page of ServiceNow AI Agents, measured as computed styles in a browser on 2026-12-18. They are used 1:1 on purpose. Colors are not protected by themselves, but a close visual match can still cause confusion or a trademark dispute. Open question for a lawyer before the first release. If it becomes a problem, only this file and the variables change.

The ServiceNow font ("ServiceNow Sans") is a proprietary, self-hosted font. It is not used here.

## Look

The app follows Frappe UI: neutral greys, a near black primary button, Inter, small radii. The brand colour is only
on Kai. The chat keeps shadcn-vue and AI Elements as components; only tokens and classes changed.

## Color tokens

The values live in `frontend/src/styles/tokens.css`, the only file with colour literals.

| Variable | Light | Dark | Use |
|---|---|---|---|
| `--cp-bg` | `#FFFFFF` | `#171717` | Surface |
| `--cp-canvas` | `#F8F8F8` | `#0F0F0F` | Behind the surface, table head |
| `--cp-line` | `#EDEDED` | `#2B2B2B` | Borders |
| `--cp-text` | `#383838` | `#D4D4D4` | Body text |
| `--cp-text-strong` | `#171717` | `#F8F8F8` | Headings |
| `--cp-subtle` | `#6E6E6E` | `#999999` | Quiet text |
| `--cp-accent` | `#171717` | `#F3F3F3` | Primary button |
| `--cp-on-accent` | `#FFFFFF` | `#171717` | Text on the primary button |

Contrast has not been measured with a tool.

## Shape and type

- Radius `0.5rem`; the chat input and message bubbles one step larger.
- Font: Inter, shipped by `frappe-ui`, self-hosted (OFL). Never loaded from a third-party server.
- Charts use a fixed palette, blue first.

## Kai, the chat persona

Avatar from `dotfaces`, variant `flat`, with states `idle`, `thinking`, `speaking`. Background color: `--cp-kai-body`. Final choice of variant and colors is part of the UI plan.

## Rules

- No literal color in component code. Use the variables.
- Text on `--cp-accent` is always `--cp-on-accent`.
- State is never shown by color alone.
