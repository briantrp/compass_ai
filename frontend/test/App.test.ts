import { createPinia } from "pinia"
import { mount } from "@vue/test-utils"
import { createMemoryHistory, createRouter, type RouteRecordRaw } from "vue-router"
import { describe, expect, it, vi } from "vitest"
import App from "@/App.vue"
import { validBoot } from "./fixtures"
import type { BootResult } from "@/boot"

const transport = { csrf_token: "t", site_name: "s", socketio_port: null, lang: "en" }

const stub = { template: "<p>page</p>" }
const routes: RouteRecordRaw[] = [
	{ path: "/chat", component: stub, meta: { kind: "chat", title: "Chat" } },
	{ path: "/settings/general", component: stub, meta: { kind: "settings", title: "General" } },
]

async function mountAt(path: string, boot: BootResult) {
	const router = createRouter({ history: createMemoryHistory(), routes })
	await router.push(path)
	await router.isReady()
	const wrapper = mount(App, { props: { boot }, global: { plugins: [router, createPinia()] } })
	await vi.dynamicImportSettled()
	return wrapper
}

describe("App", () => {
	it("shows the boot_failed gate with a reload button", async () => {
		const wrapper = await mountAt("/chat", { status: "failed", transport: null })
		expect(wrapper.text()).toContain("Compass could not start")
		expect(wrapper.find("button").exists()).toBe(true)
	})
	it("renders the shell and the route when boot is ready", async () => {
		const boot = { status: "ready", boot: validBoot, transport } satisfies BootResult
		const wrapper = await mountAt("/chat", boot)
		expect(wrapper.find("main#main").exists()).toBe(true)
		expect(wrapper.text()).toContain("page")
	})
	it("gates settings for a plain user", async () => {
		const boot = { status: "ready", boot: validBoot, transport } satisfies BootResult
		const wrapper = await mountAt("/settings/general", boot)
		expect(wrapper.text()).toContain("Settings are not available")
	})
})
