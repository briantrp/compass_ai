# Design tokens

Status: decided 2026-12-18. Source for every color, font and shape used by the chat, the admin pages and later a portal. Code reads these as CSS variables, never as literal values.

## Origin of the colors

The colors follow the public product page of ServiceNow AI Agents, measured as computed styles in a browser on 2026-12-18. They are used 1:1 on purpose. Colors are not protected by themselves, but a close visual match can still cause confusion or a trademark dispute. Open question for a lawyer before the first release. If it becomes a problem, only this file and the variables change.

The ServiceNow font ("ServiceNow Sans") is a proprietary, self-hosted font. It is not used here.

## Color tokens (measured)

| Variable | Value | Use |
|---|---|---|
| `--cp-bg` | `#032D42` | Main dark surface |
| `--cp-bg-deep` | `#021C29` | Deeper surface, overlays at 75% opacity |
| `--cp-accent` | `#62D84E` | Primary button, highlights, headline accent |
| `--cp-teal` | `#23C2CE` | Secondary accent, gradient end |
| `--cp-blue` | `#5A7AFF` | Gradient start for borders |
| `--cp-sky` | `#52B8FF` | Glow accent |
| `--cp-text` | `#D7E0E6` | Body text on dark |
| `--cp-text-strong` | `#FFFFFF` | Headings on dark |
| `--cp-on-accent` | `#032D42` | Text on the green button |
| `--cp-secondary-bg` | `#FFFFFF` | Secondary button |
| `--cp-secondary-text` | `#1D1D1D` | Text on the secondary button |
| `--cp-success-on-dark` | `#30EB23` | Success text on dark |

## Gradients (measured)

- Surface glow: `radial-gradient(100% 166.24% at 100% 100%, rgba(98,216,78,0.13) 0%, rgba(35,194,206,0.10) 33.88%, rgba(35,194,206,0) 66.37%)`
- Border: `linear-gradient(to right, #5A7AFF, #24C2CE)`
- Glow spots: `radial-gradient(circle at 20% 30%, #63DF4E, transparent 15%)` and `radial-gradient(circle at 20% 30%, #52B8FF, transparent 20%)`

## Shape

- Primary and secondary buttons are pills: radius `500px` (primary), `100px` (secondary).
- Letter spacing of headings: `-0.01em`. Line height: headings `1.1`, body `1.5`.

## Light mode (derived, not measured)

The Frappe Desk is light by default, so the chat and admin pages need a light variant. These values are my proposal and are not taken from ServiceNow.

| Variable | Value |
|---|---|
| `--cp-bg` | `#FFFFFF` |
| `--cp-bg-deep` | `#F3F6F8` |
| `--cp-text` | `#032D42` |
| `--cp-text-strong` | `#021C29` |
| accent, teal, blue | unchanged, button text stays `#032D42` |

Contrast has not been checked. Check text on green and text on teal before use (WCAG AA, 4.5:1).

## Typography

Proposed: **Onest** for headings, **Figtree** or Onest for body text. Chosen by visual comparison with the ServiceNow headline, not by measurement. Both are open fonts (OFL, license text not yet read). Ship the font files with the app (self-hosted), never load them from a third-party server.

Frappe itself uses Inter. Pages of this app that sit inside the Desk keep Inter for dense tables and forms. Onest applies to the chat, the Compass admin pages and marketing surfaces.

## Kai, the chat persona

Avatar from `dotfaces`, variant `flat`, with states `idle`, `thinking`, `speaking`. Background color: `--cp-accent` or `--cp-teal`. Final choice of variant and colors is part of the UI plan.

## Rules

- No literal color in component code. Use the variables.
- Text on `--cp-accent` is always `--cp-on-accent`.
- Gradients only on large surfaces and borders, not behind text.
- State is never shown by color alone.
