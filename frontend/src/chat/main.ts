import "../styles/fonts.css"
import "./styles/chat.css"
import { createPinia } from "pinia"
import { createApp } from "vue"
import { setTransport } from "@/api/transport"
import { resolveBoot } from "@/boot-dev"
import { installSessionExpiredBar } from "@/utils/sessionExpired"
import ChatApp from "./ChatApp.vue"
import { router } from "./router"

// The chat page: Tailwind 4 and shadcn-vue. The settings pages are the entry src/main.ts.
installSessionExpiredBar()

async function start(): Promise<void> {
	const result = await resolveBoot(window.__COMPASS_BOOT__)
	if (result.transport) {
		window.csrf_token = result.transport.csrf_token
		setTransport(result.transport)
	}
	createApp(ChatApp, { boot: result }).use(createPinia()).use(router).mount("#app")
}

void start()
