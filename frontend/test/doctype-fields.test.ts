import { expect, it, vi } from "vitest"

vi.mock("frappe-ui", () => ({ frappeRequest: vi.fn() }))
import { frappeRequest } from "frappe-ui"
import { getDoctypeFields } from "@/api/settings"

it("returns null when the DocType may not be read (403)", async () => {
	vi.mocked(frappeRequest).mockRejectedValue({ response: { status: 403 }, messages: [] })
	expect(await getDoctypeFields("ToDo")).toBeNull()
})

it("returns the fields of a readable DocType", async () => {
	vi.mocked(frappeRequest).mockResolvedValue({ docs: [{ fields: [{ fieldname: "status", label: "Status", fieldtype: "Select" }] }] })
	const result = await getDoctypeFields("ToDo")
	expect(result?.ok && result.data[0]?.fieldname).toBe("status")
})
