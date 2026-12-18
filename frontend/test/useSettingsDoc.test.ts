import { beforeEach, describe, expect, it, vi } from "vitest"
import { defineComponent, h } from "vue"
import { flushPromises } from "@vue/test-utils"
import { useSettingsDoc } from "@/composables/useSettingsDoc"
import { parseDoc, type SettingsDoc } from "@/types/admin"
import { fail, mountAt, ok, settingsDoc } from "./admin-helpers"

vi.mock("@/api/settings", () => ({ getDoc: vi.fn(), saveDoc: vi.fn() }))
import { getDoc, saveDoc } from "@/api/settings"

beforeEach(() => vi.resetAllMocks())

let handle!: ReturnType<typeof useSettingsDoc<SettingsDoc>>
const Probe = defineComponent({
	setup() {
		handle = useSettingsDoc<SettingsDoc>("Compass Settings", "Compass Settings", parseDoc<SettingsDoc>("Compass Settings"))
		return () => h("div")
	},
})

describe("useSettingsDoc", () => {
	it("tracks dirty against the loaded state and resets", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc()) as never)
		await mountAt(Probe)
		expect(handle.dirty.value).toBe(false)
		handle.doc.value!.retention_days = 5
		expect(handle.dirty.value).toBe(true)
		handle.reset()
		expect(handle.dirty.value).toBe(false)
	})

	it("marks the page dirty so leaving warns", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc()) as never)
		await mountAt(Probe)
		handle.doc.value!.enabled = 0
		const event = new Event("beforeunload", { cancelable: true })
		window.dispatchEvent(event)
		expect(event.defaultPrevented).toBe(true)
	})

	it("never overwrites on a timestamp conflict and keeps the local edit", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc()) as never)
		await mountAt(Probe)
		handle.doc.value!.retention_days = 7
		vi.mocked(saveDoc).mockResolvedValue(fail(409) as never)
		const result = await handle.save()
		await flushPromises()
		expect(result.ok).toBe(false)
		expect(handle.conflict.value).toBe(true)
		expect(handle.doc.value!.retention_days).toBe(7)
		expect(handle.dirty.value).toBe(true)
		expect(vi.mocked(getDoc)).toHaveBeenCalledTimes(1)
		expect(!result.ok && result.error.message).toContain("Someone else changed this")
	})

	it("adopts the saved document and clears dirty", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc()) as never)
		await mountAt(Probe)
		handle.doc.value!.retention_days = 7
		vi.mocked(saveDoc).mockResolvedValue(ok(settingsDoc({ retention_days: 7, modified: "later" })) as never)
		await handle.save()
		expect(handle.dirty.value).toBe(false)
		expect(handle.doc.value!.modified).toBe("later")
	})
})
