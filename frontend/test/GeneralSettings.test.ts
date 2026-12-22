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

const writeSwitch = (w: Awaited<ReturnType<typeof open>>) => w.find("input[data-test=write-actions]")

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
		expect(w.text()).toContain("Enter a whole number of 0 or more.")
		await w.find("form").trigger("submit")
		expect(saveDoc).not.toHaveBeenCalled()
		await inputs(w)[1]!.setValue("0")
		expect(w.text()).not.toContain("Enter a whole number of 0 or more.")
		vi.mocked(saveDoc).mockResolvedValue(ok(settingsDoc({ daily_token_limit: 0 })) as never)
		await w.find("form").trigger("submit")
		await flushPromises()
		expect(vi.mocked(saveDoc).mock.calls[0]![0]).toMatchObject({ daily_token_limit: 0 })
	})

	it("shows the write switch as off when the value is missing or 0", async () => {
		for (const patch of [{}, { write_actions_enabled: 0 as const }]) {
			vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc(patch)) as never)
			const w = await open()
			expect((writeSwitch(w).element as HTMLInputElement).checked).toBe(false)
			w.unmount()
		}
	})

	it("ties the warning to the write switch", async () => {
		const w = await open()
		const ids = (writeSwitch(w).attributes("aria-describedby") ?? "").split(" ")
		const text = ids.map((id) => document.getElementById(id)?.textContent ?? "").join(" ")
		expect(text).toContain("Nothing is written until the user approves the proposal.")
	})

	it("saves the write switch only after Save, on and off", async () => {
		vi.mocked(saveDoc).mockImplementation(async (doc) => ok(doc) as never)
		const w = await open()
		for (const [checked, value] of [[true, 1], [false, 0]] as const) {
			vi.mocked(saveDoc).mockClear()
			await writeSwitch(w).setValue(checked)
			expect(saveDoc).not.toHaveBeenCalled()
			await w.find("form").trigger("submit")
			await flushPromises()
			expect(vi.mocked(saveDoc).mock.calls[0]![0]).toMatchObject({ write_actions_enabled: value })
		}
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
