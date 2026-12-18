import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import SummaryDoctypes from "@/views/settings/SummaryDoctypes.vue"
import { mountAt, ok, settingsDoc } from "./admin-helpers"

vi.mock("@/api/settings", () => ({ getDoc: vi.fn(), saveDoc: vi.fn(), searchDoctypes: vi.fn() }))
import { getDoc, saveDoc, searchDoctypes } from "@/api/settings"

beforeEach(() => {
	vi.resetAllMocks()
	vi.mocked(searchDoctypes).mockResolvedValue(ok([]) as never)
})

describe("SummaryDoctypes", () => {
	it("adding and removing write the whole document", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc({ summary_doctypes: [{ document_type: "Sales Invoice" }] })) as never)
		vi.mocked(saveDoc).mockImplementation(async (d) => ok(d) as never)
		const w = await mountAt(SummaryDoctypes)
		await w.find("input").setValue("Quotation")
		await w.find("form").trigger("submit")
		expect(w.findAll("[data-test=summary-row]")).toHaveLength(2)
		await w.find("[data-test=summary-row] button").trigger("click")
		expect(w.findAll("[data-test=summary-row]")).toHaveLength(1)
		const buttons = w.findAll("button").filter((b) => b.text() === "Save")
		await buttons[0]!.trigger("click")
		await flushPromises()
		const sent = vi.mocked(saveDoc).mock.calls[0]![0] as Record<string, unknown>
		expect(sent).toMatchObject({ doctype: "Compass Settings", modified: "2026-12-18 10:00:00", summary_doctypes: [{ document_type: "Quotation" }] })
	})

	it("rejects a duplicate", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc({ summary_doctypes: [{ document_type: "Quotation" }] })) as never)
		const w = await mountAt(SummaryDoctypes)
		await w.find("input").setValue("Quotation")
		await w.find("form").trigger("submit")
		expect(w.find("[role=alert]").text()).toContain("already in the list")
	})
})
