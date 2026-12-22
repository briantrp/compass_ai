import { flushPromises, mount } from "@vue/test-utils"
import { createPinia } from "pinia"
import { createMemoryHistory, createRouter } from "vue-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import type { BootResult } from "@/boot"
import ChatApp from "@/chat/ChatApp.vue"
import { routes } from "@/chat/router"
import type { BootData } from "@/types/boot"
import { actionItem } from "./action-helpers"
import { validBoot } from "./fixtures"

const chatApi = vi.hoisted(() => ({ listConversations: vi.fn() }))
vi.mock("@/api/chat", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/chat")>()), ...chatApi }))
const actionsApi = vi.hoisted(() => ({ listActions: vi.fn() }))
vi.mock("@/api/actions", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/actions")>()), ...actionsApi }))

beforeEach(() => {
	chatApi.listConversations.mockResolvedValue({ ok: true, data: { items: [], start: 0, page_length: 20, has_more: false } })
	actionsApi.listActions.mockResolvedValue({ ok: true, data: [actionItem()] })
})

async function open(path: string, over: Partial<BootData>) {
	const router = createRouter({ history: createMemoryHistory(), routes })
	await router.push(path)
	const transport = { csrf_token: "t", site_name: "s", socketio_port: null, lang: "en" }
	const boot = { status: "ready", boot: { ...validBoot, ...over }, transport } satisfies BootResult
	const wrapper = mount(ChatApp, { props: { boot }, global: { plugins: [router, createPinia()] } })
	await flushPromises()
	return wrapper
}

describe("ChatApp gate", () => {
	it.each(["off_disabled", "off_no_provider", "off_untested"] as const)("%s closes the chat but not the approvals", async (ai_state) => {
		expect((await open("/chat", { ai_state })).text()).toContain("Kai is switched off")
		const approvals = await open("/approvals", { ai_state })
		expect(approvals.text()).not.toContain("Kai is switched off")
		expect(approvals.findAll('[data-testid="action-card"]')).toHaveLength(1)
	})
	it("still needs the role", async () => {
		const wrapper = await open("/approvals", { access: { user: false, admin: false, builder: false } })
		expect(wrapper.text()).toContain("Compass is not available for your account")
		expect(wrapper.find('[data-testid="action-card"]').exists()).toBe(false)
	})
})
