import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import OpsOverview from "@/views/settings/OpsOverview.vue"
import { fail, mountAt, ok } from "./admin-helpers"

vi.mock("@/api/admin", () => ({ getOpsOverview: vi.fn() }))
import { getOpsOverview } from "@/api/admin"

const data = {
	rag_state: "ready",
	providers: [{ provider: "main", kind: "chat", last_test_ok: true, errors_today: 1, errors_period: 4 }],
	tools: [], index: [{ app: "erpnext", doctype: "Item", pending: 2, failed: 0, last_synced_at: null, last_error_kind: null }],
	usage: [{ date: "2026-12-17", tokens_in: 10, tokens_out: 20, cost: 0.5, errors: 0 }],
}
beforeEach(() => vi.resetAllMocks())

describe("OpsOverview", () => {
	it("loads each of the three periods and has no cost column", async () => {
		vi.mocked(getOpsOverview).mockResolvedValue(ok(data) as never)
		const w = await mountAt(OpsOverview)
		expect(vi.mocked(getOpsOverview).mock.calls[0]).toEqual(["7d"])
		await w.find("[data-test=period-today]").trigger("click")
		await flushPromises()
		await w.find("[data-test=period-30d]").trigger("click")
		await flushPromises()
		expect(vi.mocked(getOpsOverview).mock.calls.map((c) => c[0])).toEqual(["7d", "today", "30d"])
		expect(w.text()).toContain("main")
		expect(w.text().toLowerCase()).not.toContain("cost")
	})

	it("tells passed, failed and untested providers apart and fills the error columns", async () => {
		const row = (provider: string, last_test_ok: boolean | null, kind = "chat") =>
			({ provider, kind, last_test_ok, errors_today: 1, errors_period: 4 })
		const providers = [row("a", true), row("b", false), row("c", null), row("gone", null, "")]
		vi.mocked(getOpsOverview).mockResolvedValue(ok({ ...data, providers }) as never)
		const w = await mountAt(OpsOverview)
		const cells = w.findAll("[aria-label=Providers] tbody tr").map((tr) => tr.findAll("td").map((td) => td.text()))
		expect(cells).toEqual([
			["a", "Works", "1", "4"],
			["b", "Failed", "1", "4"],
			["c", "Not tested", "1", "4"],
			["gone", "", "1", "4"],
		])
	})

	it("shows the empty state", async () => {
		vi.mocked(getOpsOverview).mockResolvedValue(ok({ ...data, providers: [], index: [], usage: [] }) as never)
		const w = await mountAt(OpsOverview)
		expect(w.find("[data-test=empty]").exists()).toBe(true)
	})

	it("shows the error state", async () => {
		vi.mocked(getOpsOverview).mockResolvedValue(fail() as never)
		const w = await mountAt(OpsOverview)
		expect(w.find("[data-test=error]").exists()).toBe(true)
	})
})
