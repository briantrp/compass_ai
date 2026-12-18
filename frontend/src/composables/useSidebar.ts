import { computed, ref } from "vue"

export const SIDEBAR_STORAGE_KEY = "compass:sidebar-collapsed"
const MOBILE_QUERY = "(max-width: 767px)"

function readCollapsed(): boolean {
	try {
		return localStorage.getItem(SIDEBAR_STORAGE_KEY) === "1"
	} catch {
		// blocked storage only forgets the choice
		return false
	}
}

const collapsed = ref(readCollapsed())
const mobileOpen = ref(false)
const isMobile = ref(false)
let watching = false

function watchViewport(): void {
	if (watching || typeof window === "undefined" || !window.matchMedia) return
	watching = true
	const query = window.matchMedia(MOBILE_QUERY)
	isMobile.value = query.matches
	query.addEventListener?.("change", (event) => {
		isMobile.value = event.matches
		mobileOpen.value = false
	})
}

/** Shared by the sidebar, the shell and the chat header. On a phone the bar is an overlay and starts closed. */
export function useSidebar() {
	watchViewport()
	const open = computed(() => (isMobile.value ? mobileOpen.value : !collapsed.value))

	function toggle(): void {
		if (isMobile.value) {
			mobileOpen.value = !mobileOpen.value
			return
		}
		collapsed.value = !collapsed.value
		try {
			localStorage.setItem(SIDEBAR_STORAGE_KEY, collapsed.value ? "1" : "0")
		} catch {
			// see readCollapsed
		}
	}

	function closeOverlay(): void {
		mobileOpen.value = false
	}

	return { open, isMobile, toggle, closeOverlay }
}

/** Test helper: back to the stored state and a desktop viewport. */
export function resetSidebarForTests(): void {
	collapsed.value = readCollapsed()
	mobileOpen.value = false
	isMobile.value = false
}
