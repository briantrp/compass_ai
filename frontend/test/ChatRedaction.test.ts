import { mount } from "@vue/test-utils"
import { createPinia, setActivePinia } from "pinia"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { emptyStreaming } from "@/api/stream"
import ChatMessage from "@/chat/components/ChatMessage.vue"
import { useChatStore } from "@/stores/chat"
import { ev, mountChat, server, settle, wire } from "./chat-harness"
import { msg } from "./chat-helpers"

const apiMock = vi.hoisted(() => ({
	sendMessage: vi.fn(),
	stopMessage: vi.fn(),
	listConversations: vi.fn(),
	getMessages: vi.fn(),
	deleteConversation: vi.fn(),
}))
vi.mock("@/api/chat", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/chat")>()), ...apiMock }))

const NOTICE = "Sensitive values were redacted"
const CARD = "4111 1111 1111 1111" // published test number
const RAW = `Refund card ${CARD} please`
const STORED = "Refund card [redacted: payment card] please"
const sent = (over = {}) => ({
	ok: true,
	data: { conversation: "c1", user_message: "u1", assistant_message: "a1", job_id: "j", context_status: "none", ...over },
})
const rows = (question: string) => [
	msg({ name: "a1", status: "running", content: "" }),
	msg({ name: "u1", role: "user", content: question }),
]

async function ask(wrapper: Awaited<ReturnType<typeof mountChat>>["wrapper"], text: string) {
	const box = wrapper.find("textarea")
	await box.setValue(text)
	await box.trigger("keydown", { key: "Enter" })
	await settle()
}

beforeEach(() => {
	document.body.innerHTML = ""
	vi.clearAllMocks()
	wire(apiMock)
	setActivePinia(createPinia())
})

describe("redaction notice", () => {
	it("shows only when the stream carries the redacted notice", () => {
		const text = (notices: string[]) =>
			mount(ChatMessage, { props: { message: msg({ status: "running", content: "" }), stream: { ...emptyStreaming(), notices } } }).text()
		expect(text(["redacted"])).toContain(NOTICE)
		expect(text(["context_cut"])).not.toContain(NOTICE)
		expect(text([])).not.toContain(NOTICE)
	})

	it("appears once in the page when the event arrives", async () => {
		apiMock.sendMessage.mockResolvedValue(sent({ redacted: ["payment_card"] }))
		server.stored = rows(STORED)
		const { wrapper, rt } = await mountChat()
		await ask(wrapper, RAW)
		rt.emit(ev(0, { type: "start" }))
		await settle()
		expect(wrapper.text()).not.toContain(NOTICE)
		rt.emit(ev(1, { type: "notice", code: "redacted" }))
		rt.emit(ev(2, { type: "notice", code: "redacted" }))
		await settle()
		expect(wrapper.text().split(NOTICE)).toHaveLength(2)
	})
})

describe("a redacted question", () => {
	it("is shown as stored, in the message and in the title of a new conversation", async () => {
		apiMock.sendMessage.mockResolvedValue(sent({ redacted: ["payment_card"] }))
		server.stored = rows(STORED)
		const { wrapper } = await mountChat()
		await ask(wrapper, RAW)
		expect(wrapper.text()).toContain(STORED)
		expect(document.body.innerHTML).not.toContain(CARD)
		expect(useChatStore().conversations[0]!.title).toBe(STORED)
		expect(wrapper.get("h1").text()).toBe(STORED)
	})

	it("never shows the raw title while the stored question is loading or cannot be loaded", async () => {
		apiMock.sendMessage.mockResolvedValue(sent({ redacted: ["payment_card"] }))
		const { wrapper } = await mountChat()
		apiMock.getMessages.mockResolvedValue({ ok: false, error: { code: "network", message: "", status: 0 } })
		await ask(wrapper, RAW)
		const store = useChatStore()
		expect(store.conversations[0]!.title).toBe("New conversation")
		expect(document.body.innerHTML).not.toContain(CARD)

		apiMock.getMessages.mockResolvedValue({ ok: true, data: { items: rows(STORED), start: 0, page_length: 50, has_more: false } })
		await store.refreshMessages()
		expect(store.conversations[0]!.title).toBe(STORED)
	})

	it("cuts the title at 60 characters like the server, without splitting an emoji", async () => {
		const long = `[redacted: payment card] ${"😀".repeat(50)}`
		apiMock.sendMessage.mockResolvedValue(sent({ redacted: ["payment_card"] }))
		server.stored = rows(long)
		const { wrapper } = await mountChat()
		await ask(wrapper, RAW)
		expect(useChatStore().conversations[0]!.title).toBe([...long].slice(0, 60).join(""))
	})

	it("is replaced in an existing conversation too, whose title stays", async () => {
		apiMock.sendMessage.mockResolvedValue(sent({ redacted: ["payment_card"] }))
		apiMock.listConversations.mockResolvedValue({
			ok: true,
			data: {
				items: [{ name: "c1", title: "Refunds", last_message_at: "x", context_doctype: null, context_name: null, context_accessible: true }],
				start: 0, page_length: 20, has_more: false,
			},
		})
		const { wrapper } = await mountChat(undefined, "/chat/c1")
		await useChatStore().loadFirstPage()
		server.stored = rows(STORED)
		await ask(wrapper, RAW)
		expect(wrapper.text()).toContain(STORED)
		expect(document.body.innerHTML).not.toContain(CARD)
		expect(wrapper.get("h1").text()).toBe("Refunds")
	})
})

it("a question without findings titles the conversation at once", async () => {
	apiMock.sendMessage.mockResolvedValue(sent())
	apiMock.getMessages.mockResolvedValue({ ok: false, error: { code: "network", message: "", status: 0 } })
	const { wrapper } = await mountChat()
	await ask(wrapper, "Open invoices")
	expect(useChatStore().conversations[0]!.title).toBe("Open invoices")
})
