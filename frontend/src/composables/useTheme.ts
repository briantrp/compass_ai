import { readonly, ref, type Ref } from "vue"

export type Theme = "light" | "dark"

const STORAGE_KEY = "compass:theme"

export function resolveTheme(stored: string | null, prefersDark: boolean): Theme {
	if (stored === "light" || stored === "dark") return stored
	return prefersDark ? "dark" : "light"
}

function readStored(): string | null {
	try {
		return localStorage.getItem(STORAGE_KEY)
	} catch {
		// blocked storage only forgets the choice
		return null
	}
}

const theme = ref<Theme>("light")
let initialised = false

function apply(value: Theme): void {
	theme.value = value
	document.documentElement.setAttribute("data-theme", value)
}

export function useTheme(): { theme: Readonly<Ref<Theme>>; toggle(): void } {
	if (!initialised) {
		initialised = true
		apply(resolveTheme(readStored(), window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false))
	}
	function toggle(): void {
		const next: Theme = theme.value === "dark" ? "light" : "dark"
		apply(next)
		try {
			localStorage.setItem(STORAGE_KEY, next)
		} catch {
			// see readStored
		}
	}
	return { theme: readonly(theme), toggle }
}

/** Test helper: forget the initial resolution. */
export function resetThemeForTests(): void {
	initialised = false
}
