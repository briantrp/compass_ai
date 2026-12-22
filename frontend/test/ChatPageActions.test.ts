import { beforeEach, describe, expect, it, vi } from "vitest"
import { actionItem } from "./action-helpers"
import { msg } from "./chat-helpers"
import { bootData, ev, mountChat, server, settle, wire } from "./chat-harness"

const apiMock = vi.hoisted(() => ({
	sendMessage: vi.fn(),
	stopMessage: vi.fn(),
	listConversations: vi.fn(),
	getMessages: vi.fn(),
	deleteConversation: vi.fn(),
}))
vi.mock("@/api/chat", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/chat")>()), ...apiMock }))
const actionsMock = vi.hoisted(() => ({ listActions: vi.fn() }))
vi.mock("@/api/actions", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/actions")>()), ...actionsMock }))

beforeEach(() => {
	document.body.innerHTML = ""
	vi.clearAllMocks()
	wire(apiMock)
	actionsMock.listActions.mockResolvedValue({ ok: true, data: [] })
})

describe("proposals in the chat", () => {
	it("loads the cards of a conversation again after a reload, under their answer", async () => {
		server.stored = [msg({ name: "a1", content: "Please check." }), msg({ name: "u1", role: "user", content: "Set it" })]
		actionsMock.listActions.mockResolvedValue({ ok: true, data: [actionItem()] })
		const { wrapper } = await mountChat(bootData(), "/chat/c1")
		expect(actionsMock.listActions).toHaveBeenCalledWith({ conversation: "c1" })
		expect(wrapper.findAll('[data-testid="action-card"]')).toHaveLength(1)
	})
	it("shows a card as soon as the action event arrives", async () => {
		apiMock.sendMessage.mockResolvedValue({ ok: true, data: { conversation: "c1", user_message: "u1", assistant_message: "a1", job_id: "j" } })
		server.stored = [msg({ name: "a1", status: "running", content: "" }), msg({ name: "u1", role: "user", content: "Set it" })]
		const { wrapper, rt } = await mountChat()
		await wrapper.find("textarea").setValue("Set it")
		await wrapper.find("textarea").trigger("keydown", { key: "Enter" })
		await settle()
		rt.emit(ev(0, { type: "start" }))
		rt.emit(ev(1, { type: "action", call_id: "1", action: actionItem() }))
		rt.emit(ev(2, { type: "delta", text: "Waiting for you." }))
		await settle()
		expect(wrapper.findAll('[data-testid="action-card"]')).toHaveLength(1)
		expect(wrapper.text()).toContain("Waiting for you.")
	})
})
