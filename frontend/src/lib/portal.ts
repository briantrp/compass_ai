import { inject } from "vue"

/** Overlays go to `body`, or into the shadow root of the desk bubble (P25 provides `shadowRoot`). */
export function usePortalTarget(): HTMLElement | "body" {
	// reka-ui types `to` as HTMLElement, but a ShadowRoot works at runtime (spike S1)
	const root = inject<HTMLElement | null>("shadowRoot", null)
	return root ?? "body"
}
