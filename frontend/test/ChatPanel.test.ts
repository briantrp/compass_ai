import { flushPromises, mount } from "@vue/test-utils"
import { createPinia } from "pinia"
import { describe, expect, it, vi } from "vitest"
import ChatPanel from "@/chat/views/ChatPanel.vue"
import { fakeRealtime } from "./chat-harness"
import { validBoot } from "./fixtures"

vi.mock("@/api/chat", async (importOriginal) => ({
	...(await importOriginal<typeof import("@/api/chat")>()),
	loadBoot: async () => ({ ok: true, data: validBoot }),
	listConversations: async () => ({ ok: true, data: { items: [], start: 0, page_length: 20, has_more: false } }),
}))
vi.mock("@/api/realtime", () => ({ connectRealtime: () => fakeRealtime().connection }))

describe("ChatPanel", () => {
	it("opens the pending approvals from the header", async () => {
		const transport = { csrf_token: "t", site_name: "s", socketio_port: null, lang: "en" }
		const wrapper = mount(ChatPanel, { props: { transport, context: null }, global: { plugins: [createPinia()] } })
		await flushPromises()
		await wrapper.get('button[aria-label="Pending approvals"]').trigger("click")
		expect(wrapper.emitted("navigate")).toEqual([["/compass/approvals"]])
	})
})
