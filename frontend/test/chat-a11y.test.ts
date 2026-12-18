import axe from "axe-core"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { bootData, ev, mountChat, server, settle, wire } from "./chat-harness"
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

async function violations(root: Element): Promise<string[]> {
	// jsdom has no layout: colour contrast and landmark rules need a real browser
	const result = await axe.run(root, { rules: { "color-contrast": { enabled: false }, region: { enabled: false }, "label-content-name-mismatch": { enabled: false } } })
	return result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)
}

const sent = { ok: true, data: { conversation: "c1", user_message: "u1", assistant_message: "a1", job_id: "j" } }

describe("chat accessibility (T-A11Y-1)", () => {
	it("empty state has no violations", async () => {
		const { wrapper } = await mountChat()
		expect(await violations(wrapper.element)).toEqual([])
	})
	it("streaming state has no violations and exactly one live region", async () => {
		apiMock.sendMessage.mockResolvedValue(sent)
		server.stored = [
			msg({ name: "a1", status: "running", content: "" }),
			msg({ name: "u1", role: "user", content: "Hi" }),
		]
		const { wrapper, rt } = await mountChat()
		await wrapper.find("textarea").setValue("Hi")
		await wrapper.find("textarea").trigger("keydown", { key: "Enter" })
		await settle()
		rt.emit(ev(0, { type: "start" }))
		rt.emit(ev(1, { type: "reasoning", text: "thinking" }))
		rt.emit(ev(2, { type: "tool_start", call_id: "1", name: "get_doc", summary: "ToDo T1" }))
		rt.emit(ev(3, { type: "delta", text: "Hello" }))
		await settle()
		expect(await violations(wrapper.element)).toEqual([])
		const live = wrapper.element.querySelectorAll("[aria-live], [role=status], [role=log], [role=alert]")
		expect([...live].filter((el) => el.getAttribute("aria-live") === "polite" || el.getAttribute("role") === "status")).toHaveLength(1)
		expect(wrapper.find('[role="status"]').text()).toBe("Kai is answering")
		// tokens do not change the announcement
		rt.emit(ev(4, { type: "delta", text: " world" }))
		await settle()
		expect(wrapper.find('[role="status"]').text()).toBe("Kai is answering")
	})
	it("locked state has no violations", async () => {
		const { wrapper } = await mountChat(bootData({ limit: { used: 5, max: 5, resets_at: "2026-12-19T00:00:00" } }))
		expect(await violations(wrapper.element)).toEqual([])
	})
	it("tab order: composer first, then the suggestions", async () => {
		const { wrapper } = await mountChat()
		const root: Element = wrapper.element
		const order = [...root.querySelectorAll<HTMLElement>("button, textarea, a[href], [tabindex='0']")]
			.filter((el) => !el.hasAttribute("disabled") && el.getAttribute("tabindex") !== "-1")
			.map((el) => el.tagName)
		expect(order[0]).toBe("TEXTAREA")
		expect(order.slice(1).every((tag) => tag === "BUTTON")).toBe(true)
	})
})
