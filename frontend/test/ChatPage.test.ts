import { beforeEach, describe, expect, it, vi } from "vitest"
import { bootData, ev, mountChat, server, settle, wire } from "./chat-harness"
import { POLL_MS } from "@/composables/useChatStream"
import { msg } from "./chat-helpers"

const apiMock = vi.hoisted(() => ({
	sendMessage: vi.fn(),
	stopMessage: vi.fn(),
	listConversations: vi.fn(),
	getMessages: vi.fn(),
	deleteConversation: vi.fn(),
}))
vi.mock("@/api/chat", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/chat")>()), ...apiMock }))

beforeEach(() => {
	document.body.innerHTML = ""
	vi.clearAllMocks()
	wire(apiMock)
})

const sent = { ok: true, data: { conversation: "c1", user_message: "u1", assistant_message: "a1", job_id: "j" } }

async function ask(wrapper: Awaited<ReturnType<typeof mountChat>>["wrapper"], text: string) {
	const box = wrapper.find("textarea")
	await box.setValue(text)
	await box.trigger("keydown", { key: "Enter" })
	await settle()
}

describe("ChatPage streaming (T-US-01-1)", () => {
	it("shows streamed text step by step and loads the stored answer on done", async () => {
		apiMock.sendMessage.mockResolvedValue(sent)
		server.stored = [msg({ name: "a1", status: "running", content: "" }), msg({ name: "u1", role: "user", content: "Hi" })]
		const { wrapper, rt, router } = await mountChat()
		await ask(wrapper, "Hi")
		expect(apiMock.sendMessage).toHaveBeenCalledWith(expect.objectContaining({ conversation: null, text: "Hi" }))
		expect(router.currentRoute.value.path).toBe("/chat/c1")
		expect(wrapper.find("textarea").element.value).toBe("")

		rt.emit(ev(0, { type: "start" }))
		rt.emit(ev(1, { type: "delta", text: "Hel" }))
		await settle()
		expect(wrapper.text()).toContain("Hel")
		expect(wrapper.text()).not.toContain("Hello")
		rt.emit(ev(2, { type: "delta", text: "lo" }))
		await settle()
		expect(wrapper.text()).toContain("Hello")

		server.stored = [msg({ name: "a1", content: "Hello from the server" }), msg({ name: "u1", role: "user", content: "Hi" })]
		rt.emit(ev(3, { type: "done", reason: "done", tokens_in: 1, tokens_out: 1 }))
		await settle()
		expect(wrapper.text()).toContain("Hello from the server")
	})

	it("stops with the button and with Escape, but only while an answer runs", async () => {
		apiMock.sendMessage.mockResolvedValue(sent)
		server.stored = [msg({ name: "a1", status: "running", content: "" }), msg({ name: "u1", role: "user", content: "Hi" })]
		const { wrapper, rt } = await mountChat()
		await wrapper.find("textarea").trigger("keydown", { key: "Escape" })
		expect(apiMock.stopMessage).not.toHaveBeenCalled()
		await ask(wrapper, "Hi")
		rt.emit(ev(0, { type: "start" }))
		await settle()
		await wrapper.find("textarea").trigger("keydown", { key: "Escape" })
		await settle()
		expect(apiMock.stopMessage).toHaveBeenCalledWith("a1")
		apiMock.stopMessage.mockClear()
		await wrapper.find('button[aria-label^="Stop"]').trigger("click")
		await settle()
		// a second stop while stopping is ignored
		expect(apiMock.stopMessage).not.toHaveBeenCalled()
	})

	it("keeps the text in the input when the server refuses (417)", async () => {
		apiMock.sendMessage.mockResolvedValue({ ok: false, error: { code: "answer_running", message: "", status: 417 } })
		const { wrapper } = await mountChat()
		await ask(wrapper, "Keep me")
		expect(wrapper.find("textarea").element.value).toBe("Keep me")
		expect(wrapper.find('[role="alert"]').text()).toContain("still answering")
	})

	it("shows an error answer with Try again that sends the same text", async () => {
		apiMock.sendMessage.mockResolvedValue(sent)
		server.stored = [msg({ name: "a1", status: "running", content: "" }), msg({ name: "u1", role: "user", content: "Again" })]
		const { wrapper, rt } = await mountChat()
		await ask(wrapper, "Again")
		server.stored = [
			msg({ name: "a1", status: "error", error_kind: "timeout", content: "" }),
			msg({ name: "u1", role: "user", content: "Again" }),
		]
		rt.emit(ev(0, { type: "start" }))
		rt.emit(ev(1, { type: "error", error_kind: "timeout", error_id: null }))
		await settle()
		expect(wrapper.text()).toContain("did not answer in time")
		apiMock.sendMessage.mockClear()
		await wrapper.findAll("button").find((b) => b.text() === "Try again")?.trigger("click")
		await settle()
		expect(apiMock.sendMessage).toHaveBeenCalledWith(expect.objectContaining({ text: "Again" }))
	})

	it("ignores events of other messages and conversations", async () => {
		apiMock.sendMessage.mockResolvedValue(sent)
		server.stored = [msg({ name: "a1", status: "running", content: "" }), msg({ name: "u1", role: "user", content: "Hi" })]
		const { wrapper, rt } = await mountChat()
		await ask(wrapper, "Hi")
		rt.emit({ ...ev(0, { type: "start" }), message: "other" })
		rt.emit({ ...ev(1, { type: "delta", text: "STRANGER" }), conversation: "zzz" })
		rt.emit(ev(0, { type: "start" }))
		await settle()
		expect(wrapper.text()).not.toContain("STRANGER")
	})

	it("reloads the stored state after a reconnect", async () => {
		apiMock.sendMessage.mockResolvedValue(sent)
		server.stored = [msg({ name: "a1", status: "running", content: "" }), msg({ name: "u1", role: "user", content: "Hi" })]
		const { wrapper, rt } = await mountChat()
		await ask(wrapper, "Hi")
		server.stored = [msg({ name: "a1", content: "Saved while offline" }), msg({ name: "u1", role: "user", content: "Hi" })]
		rt.reconnect()
		await settle()
		expect(wrapper.text()).toContain("Saved while offline")
	})
})

describe("ChatPage without a socket and after a reload", () => {
	it("polls the stored answer when no stream event arrives", async () => {
		apiMock.sendMessage.mockResolvedValue(sent)
		server.stored = [msg({ name: "a1", status: "running", content: "" }), msg({ name: "u1", role: "user", content: "Hi" })]
		const { wrapper } = await mountChat()
		await ask(wrapper, "Hi")
		expect(wrapper.text()).not.toContain("Polled answer")
		server.stored = [msg({ name: "a1", content: "\n\nPolled answer" }), msg({ name: "u1", role: "user", content: "Hi" })]
		await new Promise((resolve) => setTimeout(resolve, POLL_MS + 300))
		await settle()
		expect(wrapper.text()).toContain("Polled answer")
	}, 8000)

	it("shows a stored conversation opened by its URL, oldest message first", async () => {
		server.stored = [
			msg({ name: "a1", content: "Es gibt 46 Kunden.", error_kind: "" as never }),
			msg({ name: "u1", role: "user", content: "Wie viele Kunden gibt es?" }),
		]
		const { wrapper } = await mountChat(bootData(), "/chat/c1")
		const text = wrapper.text()
		expect(text.indexOf("Wie viele Kunden")).toBeGreaterThanOrEqual(0)
		expect(text.indexOf("Wie viele Kunden")).toBeLessThan(text.indexOf("Es gibt 46 Kunden."))
	})
})

describe("ChatPage locked states (US-18, US-22)", () => {
	it("locks the composer when the daily limit is reached", async () => {
		const limit = { used: 10, max: 10, resets_at: "2026-12-19T00:00:00" }
		const { wrapper } = await mountChat(bootData({ limit }))
		expect(wrapper.find("textarea").attributes("disabled")).toBeDefined()
		expect(wrapper.text()).toContain("Your daily AI limit is reached")
	})
	it("shows the RAG notice", async () => {
		const { wrapper } = await mountChat(bootData({ rag: "off_no_vector" }))
		expect(wrapper.text()).toContain("this database has no vector support")
	})
})

describe("ChatPage composer", () => {
	it("empties the field as soon as the server accepted the question, before the answer ends", async () => {
		apiMock.sendMessage.mockResolvedValue(sent)
		server.stored = [msg({ name: "a1", status: "running", content: "" }), msg({ name: "u1", role: "user", content: "Hi" })]
		const { wrapper, rt } = await mountChat()
		await ask(wrapper, "Hi")
		rt.emit(ev(0, { type: "start" }))
		await settle()
		expect(wrapper.find("textarea").element.value).toBe("")
	})
})
