import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import GeneralSettings from "@/views/settings/GeneralSettings.vue"
import { mountAt, ok, settingsDoc } from "./admin-helpers"

vi.mock("@/api/settings", () => ({ getDoc: vi.fn(), saveDoc: vi.fn(), listDocs: vi.fn() }))
import { getDoc, listDocs, saveDoc } from "@/api/settings"

beforeEach(() => {
	vi.resetAllMocks()
	vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc()) as never)
	vi.mocked(listDocs).mockResolvedValue(ok({ items: [], hasMore: false }) as never)
})
const open = () => mountAt(GeneralSettings, "/settings/general")
const inputs = (w: Awaited<ReturnType<typeof open>>) => w.findAll("input[type=number]")

describe("GeneralSettings", () => {
	it("rejects 0 and negative retention", async () => {
		const w = await open()
		for (const bad of ["0", "-3"]) {
			await inputs(w)[0]!.setValue(bad)
			expect(w.text()).toContain("Enter a whole number of 1 or more.")
			await w.find("form").trigger("submit")
		}
		expect(saveDoc).not.toHaveBeenCalled()
	})

	it("rejects a negative limit but allows 0 (unlimited)", async () => {
		const w = await open()
		await inputs(w)[1]!.setValue("-1")
		expect(w.text()).toContain("0 means no limit")
		await inputs(w)[1]!.setValue("0")
		expect(w.text()).not.toContain("0 means no limit")
	})

	it("saves the whole document", async () => {
		vi.mocked(saveDoc).mockResolvedValue(ok(settingsDoc({ retention_days: 30 })) as never)
		const w = await open()
		await inputs(w)[0]!.setValue("30")
		await w.find("form").trigger("submit")
		await flushPromises()
		const sent = vi.mocked(saveDoc).mock.calls[0]![0] as Record<string, unknown>
		expect(sent).toMatchObject({ doctype: "Compass Settings", modified: "2026-12-18 10:00:00", retention_days: 30, apps: [] })
		expect(w.text()).toContain("Saved.")
	})
})
