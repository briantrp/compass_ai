import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import ProviderList from "@/views/settings/ProviderList.vue"
import { fail, mountAt, ok } from "./admin-helpers"

vi.mock("@/api/settings", () => ({ listDocs: vi.fn() }))
import { listDocs } from "@/api/settings"

const row = (i: number) => ({ name: `p${i}`, provider_name: `p${i}`, kind: "chat", model: "m", last_test_ok: 1, last_test_at: "t", last_test_error_kind: "" })
beforeEach(() => vi.resetAllMocks())

describe("ProviderList", () => {
	it("shows the 21st entry after Load more", async () => {
		const first = Array.from({ length: 20 }, (_, i) => row(i))
		vi.mocked(listDocs)
			.mockResolvedValueOnce(ok({ items: first, hasMore: true }) as never)
			.mockResolvedValueOnce(ok({ items: [row(20)], hasMore: false }) as never)
		const w = await mountAt(ProviderList)
		expect(w.findAll("[data-test=row]")).toHaveLength(20)
		await w.find("[data-test=more]").trigger("click")
		await flushPromises()
		expect(w.findAll("[data-test=row]")).toHaveLength(21)
		expect(vi.mocked(listDocs).mock.calls[1]![1]).toMatchObject({ start: 20, pageLength: 20 })
		expect(w.find("[data-test=more]").exists()).toBe(false)
	})

	it("shows the empty state with Add provider", async () => {
		vi.mocked(listDocs).mockResolvedValue(ok({ items: [], hasMore: false }) as never)
		const w = await mountAt(ProviderList)
		expect(w.find("[data-test=empty]").text()).toContain("Add provider")
	})

	it("shows an error", async () => {
		vi.mocked(listDocs).mockResolvedValue(fail() as never)
		const w = await mountAt(ProviderList)
		expect(w.find("[role=alert]").exists()).toBe(true)
	})
})
