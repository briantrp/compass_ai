import { setSessionExpiredHandler } from "@/api/client"
import { __ } from "@/i18n/translate"

/** One bar on top of the page: the login link keeps the current path as the way back. */
export function installSessionExpiredBar(): void {
	setSessionExpiredHandler(() => {
		const bar = document.createElement("div")
		bar.setAttribute("role", "alert")
		bar.className = "fixed inset-x-0 top-0 z-50 bg-cp-bg-deep p-3 text-center text-cp-text"
		bar.append(document.createTextNode(`${__("Session expired. Log in again to continue.")} `))
		const link = document.createElement("a")
		link.href = `/login?redirect-to=${encodeURIComponent(location.pathname)}`
		link.className = "underline"
		link.textContent = __("Log in")
		bar.append(link)
		document.body.append(bar)
	})
}
