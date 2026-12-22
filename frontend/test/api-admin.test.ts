import { beforeEach, describe, expect, it, vi } from "vitest"

vi.mock("frappe-ui", () => ({ frappeRequest: vi.fn() }))
import { frappeRequest } from "frappe-ui"
import { approvePrivateAddress, getOpsOverview, listApps, reindex, testProvider } from "@/api/admin"
import { deleteDoc, getDoc, insertDoc, listDocs, saveDoc } from "@/api/settings"

const mock = vi.mocked(frappeRequest)
const last = () => mock.mock.calls.at(-1)![0] as { url: string; method: string; params: Record<string, unknown> }
beforeEach(() => mock.mockClear())

describe("admin client: verbs and method names (DD section 6)", () => {
	it("uses POST for test, approve and reindex", async () => {
		mock.mockResolvedValue({ ok: true, error_kind: null, latency_ms: 1, dimension: null, needs_reindex: false })
		await testProvider("p")
		expect(last()).toMatchObject({ url: "/api/method/compass_ai.api.admin.test_provider", method: "POST" })
		mock.mockResolvedValue({ provider: "p", approved: true, address: "h:443" })
		await approvePrivateAddress("p", "h:443")
		expect(last()).toMatchObject({ url: "/api/method/compass_ai.api.admin.approve_private_address", method: "POST" })
		mock.mockResolvedValue({ ok: true }) // the exact answer of confirm_reindex
		expect(await reindex({ signature: "a|b|3" })).toEqual({ ok: true, data: { ok: true } })
		expect(last()).toMatchObject({ url: "/api/method/compass_ai.api.admin.confirm_reindex", method: "POST" })
		expect(last().params).toEqual({ signature: "a|b|3" })
	})

	it("uses GET for apps and the overview, and maps the period to days", async () => {
		mock.mockResolvedValue({ items: [] })
		await listApps()
		expect(last()).toMatchObject({ url: "/api/method/compass_ai.api.admin.list_apps", method: "GET" })
		mock.mockResolvedValue({ providers: [], tools: [], index: [], usage: [] })
		await getOpsOverview("30d")
		expect(last()).toMatchObject({ method: "GET", params: { days: 30 } })
	})

	it("rejects a malformed answer", async () => {
		mock.mockResolvedValue({ nope: true })
		const result = await testProvider("p")
		expect(result.ok).toBe(false)
	})
})

describe("settings client", () => {
	it("sends the whole document on save and insert", async () => {
		const doc = { doctype: "Compass Settings", name: "Compass Settings", modified: "t", enabled: 1 }
		mock.mockResolvedValue(doc)
		const parse = (r: unknown) => r as typeof doc
		await saveDoc(doc, parse)
		expect(last()).toMatchObject({ url: "/api/method/frappe.client.save", method: "POST", params: { doc } })
		await insertDoc(doc, parse)
		expect(last().url).toBe("/api/method/frappe.client.insert")
		await getDoc("Compass Settings", "Compass Settings", parse)
		expect(last()).toMatchObject({ method: "GET", params: { doctype: "Compass Settings" } })
		mock.mockResolvedValue("ok")
		expect((await deleteDoc("Compass Skill", "x")).ok).toBe(true)
	})

	it("asks for one row more than the page and reports has_more", async () => {
		mock.mockResolvedValue(Array.from({ length: 21 }, (_, i) => ({ name: `n${i}` })))
		const result = await listDocs("Compass Provider", { fields: ["name"], start: 20, pageLength: 20 }, (r) => r)
		expect(last().params).toMatchObject({ limit_start: 20, limit_page_length: 21 })
		expect(result.ok && result.data.items.length).toBe(20)
		expect(result.ok && result.data.hasMore).toBe(true)
	})

})
