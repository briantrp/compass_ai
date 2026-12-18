import "./styles/base.css"
import { createPinia } from "pinia"
import { createApp } from "vue"
import { frappeRequest, setConfig } from "frappe-ui"
import App from "./App.vue"
import { setTransport } from "./api/transport"
import { resolveBoot } from "./boot-dev"
import { router } from "./router"
import { installSessionExpiredBar } from "./utils/sessionExpired"

// The settings pages: Tailwind 3 and Frappe UI. The chat page is a separate entry (chat/main.ts).
setConfig("resourceFetcher", frappeRequest)
installSessionExpiredBar()

async function start(): Promise<void> {
	// P23: in `yarn dev` without a Jinja page the boot comes from API-06
	const result = await resolveBoot(window.__COMPASS_BOOT__)
	if (result.transport) {
		window.csrf_token = result.transport.csrf_token
		setTransport(result.transport)
	}
	createApp(App, { boot: result }).use(createPinia()).use(router).mount("#app")
}

void start()
