import { flushPromises, mount } from "@vue/test-utils"
import { describe, expect, it, vi } from "vitest"
import { parseAction } from "@/api/actions"
import ActionCard from "@/chat/components/ActionCard.vue"

const api = vi.hoisted(() => ({ approveAction: vi.fn(), rejectAction: vi.fn(), getAction: vi.fn() }))
vi.mock("@/api/actions", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/actions")>()), ...api }))

const rows = [
	{ item: "Hosting", qty: 2 },
	{ item: "Support", qty: 1 },
]
const raw = {
	name: "a1",
	tool: "create_draft",
	status: "pending",
	reference_doctype: "Sales Invoice",
	reference_name: "",
	changes: [
		{ fieldname: "customer", label: "Customer", old: "", new: "ACME", fieldtype: "Link" },
		{
			fieldname: "items",
			label: "Items",
			old: "",
			new: rows,
			fieldtype: "Table",
			columns: [
				{ fieldname: "item", label: "Item", fieldtype: "Data" },
				{ fieldname: "qty", label: "Quantity", fieldtype: "Float" },
			],
		},
	],
}

const card = () => mount(ActionCard, { props: { action: parseAction(raw)! } })

describe("ActionCard with table rows", () => {
	it("shows every row under its column headings", () => {
		const table = card().get("table")
		expect(table.findAll("th").map((c) => c.text())).toEqual(["Item", "Quantity"])
		expect(table.findAll("tbody tr").map((r) => r.findAll("td").map((c) => c.text()))).toEqual([
			["Hosting", "2"],
			["Support", "1"],
		])
	})

	it("keeps the rows as a table while the other fields are edited, and sends them unchanged", async () => {
		api.approveAction.mockResolvedValue({ ok: false, error: { code: "unknown", message: "no" } })
		api.getAction.mockResolvedValue({ ok: false, error: { code: "unknown", message: "no" } })
		const w = card()
		await w.findAll("button").find((b) => b.text() === "Edit")!.trigger("click")
		expect(w.findAll("textarea")).toHaveLength(0)
		expect(w.find("table").exists()).toBe(true)
		await w.get("input").setValue("Globex")
		await w.findAll("button").find((b) => b.text() === "Approve edited")!.trigger("click")
		await flushPromises()
		expect(api.approveAction).toHaveBeenCalledWith("a1", { values: { customer: "Globex", items: rows } })
	})

	it("rejects an action whose table is not a list of rows", () => {
		const bad = { ...raw, changes: [{ ...raw.changes[1], new: "two rows" }] }
		expect(parseAction(bad)).toBeNull()
	})
})
