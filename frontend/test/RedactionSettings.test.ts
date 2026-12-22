import { flushPromises } from "@vue/test-utils"
import { beforeEach, describe, expect, it, vi } from "vitest"
import GeneralSettings from "@/views/settings/GeneralSettings.vue"
import { mountAt, ok, settingsDoc } from "./admin-helpers"

vi.mock("@/api/settings", () => ({ getDoc: vi.fn(), saveDoc: vi.fn(), listDocs: vi.fn() }))
import { getDoc, listDocs, saveDoc } from "@/api/settings"

type Wrapper = Awaited<ReturnType<typeof mountAt>>
const open = () => mountAt(GeneralSettings, "/settings/general")

/** Found by its label, so the test also fails when the label is not tied to the control. */
function box(w: Wrapper, label: string) {
	const id = w.findAll("label").find((l) => l.text() === label)?.attributes("for")
	return w.get<HTMLInputElement>(`input[type=checkbox][id="${id}"]`)
}

const SWITCHES = [
	["Redact payment card numbers", "redact_payment_cards", "redact_ibans"],
	["Redact IBANs", "redact_ibans", "redact_payment_cards"],
] as const

beforeEach(() => {
	vi.resetAllMocks()
	document.body.innerHTML = ""
	vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc({ redact_payment_cards: 1, redact_ibans: 1 })) as never)
	vi.mocked(listDocs).mockResolvedValue(ok({ items: [], hasMore: false }) as never)
	vi.mocked(saveDoc).mockImplementation(async (doc) => ok(doc) as never)
})

describe.each(SWITCHES)("%s", (label, field, other) => {
	it("is on for 1 and for a missing value, off only for 0", async () => {
		for (const [patch, checked] of [[{ [field]: 1 }, true], [{}, true], [{ [field]: 0 }, false]] as const) {
			vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc(patch)) as never)
			const w = await open()
			expect(box(w, label).element.checked).toBe(checked)
			w.unmount()
		}
	})

	it("saves off and on again, only after Save, and leaves the other switch alone", async () => {
		const w = await open()
		for (const [checked, value] of [[false, 0], [true, 1]] as const) {
			vi.mocked(saveDoc).mockClear()
			await box(w, label).setValue(checked)
			expect(saveDoc).not.toHaveBeenCalled()
			await w.find("form").trigger("submit")
			await flushPromises()
			expect(vi.mocked(saveDoc).mock.calls[0]![0]).toMatchObject({ [field]: value, [other]: 1 })
			expect(box(w, label).element.checked).toBe(checked)
		}
	})
})
