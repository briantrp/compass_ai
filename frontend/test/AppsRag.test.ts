import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import AppsRag from "@/views/settings/AppsRag.vue"
import { mountAt, ok, settingsDoc } from "./admin-helpers"

vi.mock("@/api/settings", () => ({ getDoc: vi.fn(), saveDoc: vi.fn() }))
vi.mock("@/api/admin", () => ({ listApps: vi.fn(), getOpsOverview: vi.fn(), reindex: vi.fn() }))
import { getOpsOverview, listApps, reindex } from "@/api/admin"
import { getDoc, saveDoc } from "@/api/settings"

beforeEach(() => {
	vi.resetAllMocks()
	vi.mocked(listApps).mockResolvedValue(ok([{ app: "erpnext", title: "ERPNext", installed: true, rag_enabled: false, records_enabled: false }]) as never)
	vi.mocked(getOpsOverview).mockResolvedValue(ok({ providers: [], tools: [], usage: [], index: [{ app: "erpnext", doctype: "Item", pending: 3, failed: 0, last_synced_at: null, last_error_kind: null }] }) as never)
})

describe("AppsRag", () => {
	it("warns without an embedding provider and writes an app row on toggle", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc()) as never)
		vi.mocked(saveDoc).mockImplementation(async (d) => ok(d) as never)
		const w = await mountAt(AppsRag)
		expect(w.find("[data-test=no-embedding]").exists()).toBe(true)
		await w.find("[data-test=app-row] [role=switch], [data-test=app-row] input").trigger("click")
		await w.findAll("button").find((b) => b.text() === "Save")!.trigger("click")
		await flushPromises()
		expect(vi.mocked(saveDoc).mock.calls[0]![0]).toMatchObject({ apps: [{ app: "erpnext", rag_enabled: 1 }] })
	})

	it("writes records_enabled with its own switch", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc()) as never)
		vi.mocked(saveDoc).mockImplementation(async (d) => ok(d) as never)
		const w = await mountAt(AppsRag)
		const switches = w.findAll("[data-test=app-row] [role=switch], [data-test=app-row] input")
		await switches[1]!.trigger("click")
		await w.findAll("button").find((b) => b.text() === "Save")!.trigger("click")
		await flushPromises()
		expect(vi.mocked(saveDoc).mock.calls[0]![0]).toMatchObject({
			apps: [{ app: "erpnext", rag_enabled: 0, records_enabled: 1 }],
		})
	})

	it("offers the rebuild when the index is stale and confirms with the signature", async () => {
		vi.mocked(getDoc).mockImplementation(async (doctype: string) =>
			(doctype === "Compass Provider"
				? ok({ doctype, name: "emb", modified: "t", model: "m3", embedding_dimension: 1024 })
				: ok(settingsDoc({ rag_state: "needs_reindex", embedding_provider: "emb" }))) as never,
		)
		vi.mocked(reindex).mockResolvedValue(ok({ ok: true }) as never)
		const w = await mountAt(AppsRag)
		await w.find("[data-test=open-reindex]").trigger("click")
		await flushPromises()
		document.body.querySelector<HTMLElement>("[data-test=confirm]")!.click()
		await flushPromises()
		expect(reindex).toHaveBeenCalledWith({ signature: "emb|m3|1024" })
		expect(w.find("[role=alert]").exists()).toBe(false)
	})
})
