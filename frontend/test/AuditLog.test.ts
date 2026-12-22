import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises, mount } from "@vue/test-utils"
import AuditLog from "@/views/settings/AuditLog.vue"
import { fail, ok } from "./admin-helpers"

vi.mock("@/api/admin", () => ({ listAuditEvents: vi.fn() }))
import { listAuditEvents } from "@/api/admin"

const row = (name: string, action = "TOOL_ACTION_EXECUTED") => ({
	name,
	action,
	entity: "Compass Action",
	entity_id: `ACT-${name}`,
	user: "a@example.com",
	timestamp: "2026-12-22 10:00:00.123456",
	details: { fields: ["<img src=x>"] },
})
const page = (items: ReturnType<typeof row>[], hasMore = false) => ok({ items, hasMore }) as never
const none = { action: "", user: "", entity: "", from_date: "", to_date: "" }

async function show() {
	const wrapper = mount(AuditLog)
	await flushPromises()
	return wrapper
}

beforeEach(() => vi.resetAllMocks())

describe("AuditLog", () => {
	it("lists events, with details as text and unknown actions as their code", async () => {
		vi.mocked(listAuditEvents).mockResolvedValue(page([row("1"), row("2", "SOMETHING_NEW")]))
		const w = await show()
		expect(listAuditEvents).toHaveBeenCalledWith(none, 0)
		const rows = w.findAll("[data-test=row]")
		expect(rows[0]!.text()).toContain("Change carried out")
		expect(rows[0]!.text()).toContain("2026-12-22 10:00:00")
		expect(rows[1]!.text()).toContain("SOMETHING_NEW")
		expect(w.find("img").exists()).toBe(false)
	})

	it("sends the filters and keeps them for the next page", async () => {
		vi.mocked(listAuditEvents).mockResolvedValue(page([row("1")], true))
		const w = await show()
		await w.find("input[type=text]").setValue("a@example.com")
		await w.find("[data-test=filters]").trigger("submit")
		await flushPromises()
		const filtered = { ...none, user: "a@example.com" }
		expect(listAuditEvents).toHaveBeenLastCalledWith(filtered, 0)
		await w.find("input[type=text]").setValue("typed, not applied")
		await w.find("[data-test=more]").trigger("click")
		await flushPromises()
		expect(listAuditEvents).toHaveBeenLastCalledWith(filtered, 1)
		expect(w.findAll("[data-test=row]")).toHaveLength(2)
	})

	it("says when there is nothing and when loading fails", async () => {
		vi.mocked(listAuditEvents).mockResolvedValue(page([]))
		expect((await show()).find("[data-test=empty]").exists()).toBe(true)
		vi.mocked(listAuditEvents).mockResolvedValue(fail(403) as never)
		expect((await show()).find("[data-test=error]").exists()).toBe(true)
	})
})
