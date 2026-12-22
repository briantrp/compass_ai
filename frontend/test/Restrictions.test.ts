import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import { FormControl } from "frappe-ui"
import Restrictions from "@/views/settings/Restrictions.vue"
import { fail, mountAt, ok } from "./admin-helpers"

vi.mock("@/api/settings", () => ({ getDoctypeFields: vi.fn(), searchDoctypes: vi.fn() }))
vi.mock("@/api/admin", () => ({ listToolsSkills: vi.fn() }))
vi.mock("@/api/restrictions", () => ({
	listRestrictions: vi.fn(), addRestriction: vi.fn(), removeRestriction: vi.fn(), listRoles: vi.fn(),
}))
import { listToolsSkills } from "@/api/admin"
import { addRestriction, listRestrictions, listRoles, removeRestriction } from "@/api/restrictions"

const rule = { name: "r1", role: "Sales User", restriction_type: "Field", tool: null, document_type: "Customer", fieldname: "tax_id" }

beforeEach(() => {
	vi.resetAllMocks()
	vi.mocked(listRestrictions).mockResolvedValue(ok({ items: [rule], hasMore: false }) as never)
	vi.mocked(listRoles).mockResolvedValue(ok(["Sales User"]) as never)
	vi.mocked(listToolsSkills).mockResolvedValue(ok([{ kind: "tool", name: "run_report" }]) as never)
})

describe("Restrictions", () => {
	it("lists the rules with their target", async () => {
		const w = await mountAt(Restrictions)
		expect(w.find("[data-test=rule-row]").text()).toContain("Customer: tax_id")
	})

	it("adds a tool rule with only the tool as target", async () => {
		vi.mocked(addRestriction).mockResolvedValue(ok(rule) as never)
		const w = await mountAt(Restrictions)
		const control = (label: string) => w.findAllComponents(FormControl).find((c) => c.attributes("data-test") === label || c.props("label") === label)!
		control("Role").vm.$emit("update:modelValue", "Sales User")
		control("Tool").vm.$emit("update:modelValue", "run_report")
		await flushPromises()
		await w.find("form").trigger("submit")
		await flushPromises()
		expect(addRestriction).toHaveBeenCalledWith({
			role: "Sales User", restriction_type: "Tool", tool: "run_report", document_type: null, fieldname: null,
		})
	})

	it("does not send an incomplete rule and shows the server's refusal", async () => {
		vi.mocked(removeRestriction).mockResolvedValue(fail(417, "Not allowed here") as never)
		const w = await mountAt(Restrictions)
		await w.find("form").trigger("submit")
		expect(addRestriction).not.toHaveBeenCalled()
		await w.find("[data-test=rule-row] button").trigger("click")
		await flushPromises()
		expect(w.find("[data-test=form-error]").text()).toContain("Not allowed here")
	})
})
