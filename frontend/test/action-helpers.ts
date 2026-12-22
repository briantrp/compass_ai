import type { ActionItem } from "@/types/actions"

export const actionItem = (over: Partial<ActionItem> = {}): ActionItem => ({
	name: "ACT1",
	tool: "update_document",
	status: "pending",
	reference_doctype: "ToDo",
	reference_name: "T1",
	changes: [{ fieldname: "priority", label: "Priority", old: "Low", new: "High" }],
	text: "",
	error: "",
	created: "2026-12-22 10:00:00.000000",
	expires_on: "2026-12-29 10:00:00.000000",
	message: "a1",
	agent_run: "",
	...over,
})
