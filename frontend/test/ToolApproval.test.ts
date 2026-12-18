import { flushPromises, mount } from "@vue/test-utils"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { applyEvent, emptyStreaming, parseStreamEvent } from "@/api/stream"
import ToolApproval from "@/chat/components/ToolApproval.vue"

const api = vi.hoisted(() => ({ confirmTool: vi.fn() }))
vi.mock("@/api/chat", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/chat")>()), ...api }))

const base = { conversation: "c", message: "m" }

describe("confirmation events", () => {
	it("parses confirm_request and confirm_result", () => {
		expect(parseStreamEvent({ ...base, seq: 1, type: "confirm_request", call_id: "t1", name: "update_doc", summary: "ToDo T1" })).toMatchObject({ type: "confirm_request" })
		expect(parseStreamEvent({ ...base, seq: 2, type: "confirm_result", call_id: "t1", approved: true })).toMatchObject({ approved: true })
		expect(parseStreamEvent({ ...base, seq: 2, type: "confirm_result", call_id: "t1" })).toBeNull()
	})
	it("a request waits for the user, the answer starts or fails the step", () => {
		const start = { ...emptyStreaming() }
		const asked = applyEvent(start, { ...base, seq: 0, type: "confirm_request", call_id: "t1", name: "update_doc", summary: "ToDo T1" }, -1).state
		expect(asked.status === "streaming" && asked.tools[0]).toMatchObject({ status: "pending", approval: "requested" })
		const yes = applyEvent(asked, { ...base, seq: 1, type: "confirm_result", call_id: "t1", approved: true }, 0).state
		expect(yes.status === "streaming" && yes.tools[0]).toMatchObject({ approval: "accepted", status: "running" })
		const no = applyEvent(asked, { ...base, seq: 1, type: "confirm_result", call_id: "t1", approved: false }, 0).state
		expect(no.status === "streaming" && no.tools[0]).toMatchObject({ approval: "rejected", status: "error" })
	})
})

describe("ToolApproval (demo data)", () => {
	beforeEach(() => vi.clearAllMocks())
	const props = { message: "m", callId: "t1", name: "update_doc", summary: "ToDo T1", approval: "requested" as const }

	it("shows Allow and Deny, sends the answer and then says what the user chose", async () => {
		api.confirmTool.mockResolvedValue({ ok: true, data: { ok: true } })
		const wrapper = mount(ToolApproval, { props })
		expect(wrapper.text()).toContain("Kai wants to run update_doc: ToDo T1")
		const allow = wrapper.findAll("button").find((b) => b.text() === "Allow")!
		await allow.trigger("click")
		await flushPromises()
		expect(api.confirmTool).toHaveBeenCalledWith("m", "t1", true)
		expect(wrapper.text()).toContain("You allowed update_doc.")
		expect(wrapper.find("button").exists()).toBe(false)
	})
	it("shows the refusal of the server", async () => {
		api.confirmTool.mockResolvedValue({ ok: false, error: { code: "no_confirmation", message: "x", status: 417 } })
		const wrapper = mount(ToolApproval, { props })
		await wrapper.findAll("button").find((b) => b.text() === "Deny")!.trigger("click")
		await flushPromises()
		expect(wrapper.get('[role="alert"]').text()).toContain("No tools need confirmation yet.")
	})
	it("follows a decision that came through the stream", () => {
		const wrapper = mount(ToolApproval, { props: { ...props, approval: "rejected" } })
		expect(wrapper.text()).toContain("You denied update_doc.")
	})
})
