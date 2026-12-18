import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import FieldBlocks from "@/views/settings/FieldBlocks.vue"
import { mountAt, ok, settingsDoc } from "./admin-helpers"

vi.mock("@/api/settings", () => ({
	getDoc: vi.fn(), saveDoc: vi.fn(), searchDoctypes: vi.fn(), getDoctypeFields: vi.fn(),
}))
import { getDoc, getDoctypeFields, searchDoctypes } from "@/api/settings"

beforeEach(() => {
	vi.resetAllMocks()
	vi.mocked(searchDoctypes).mockResolvedValue(ok([]) as never)
})

describe("FieldBlocks", () => {
	it("keeps the fixed password row without a remove button", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc({ field_blocks: [{ document_type: "User", fieldname: "phone" }] })) as never)
		const w = await mountAt(FieldBlocks)
		const fixed = w.find("[data-test=fixed-row]")
		expect(fixed.text()).toContain("All fields of type Password")
		expect(fixed.find("button").exists()).toBe(false)
		expect(w.findAll("[data-test=block-row]")).toHaveLength(1)
	})

	it("falls back to free input with a hint when the DocType cannot be read", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc()) as never)
		vi.mocked(getDoctypeFields).mockResolvedValue(null)
		const w = await mountAt(FieldBlocks)
		await w.find("input").setValue("Customer")
		await flushPromises()
		expect(w.find("[data-test=unverified]").text()).toContain("Not verified here. The server checks the name.")
	})

	it("rejects a duplicate", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc({ field_blocks: [{ document_type: "Customer", fieldname: "iban" }] })) as never)
		vi.mocked(getDoctypeFields).mockResolvedValue(null)
		const w = await mountAt(FieldBlocks)
		const [doctype] = w.findAll("input")
		await doctype!.setValue("Customer")
		await flushPromises()
		await w.findAll("input")[1]!.setValue("iban")
		await w.find("form").trigger("submit")
		expect(w.find("[data-test=form-error]").text()).toContain("already blocked")
		expect(w.findAll("[data-test=block-row]")).toHaveLength(1)
	})

	it("adds a new pair", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc()) as never)
		vi.mocked(getDoctypeFields).mockResolvedValue(null)
		const w = await mountAt(FieldBlocks)
		await w.findAll("input")[0]!.setValue("Customer")
		await flushPromises()
		await w.findAll("input")[1]!.setValue("iban")
		await w.find("form").trigger("submit")
		expect(w.findAll("[data-test=block-row]")).toHaveLength(1)
	})
})
